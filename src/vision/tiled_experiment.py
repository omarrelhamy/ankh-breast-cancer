"""Task 3B: one paired validation-only inference experiment; zero training.

Default preflight hashes inputs without loading models. Run only after GPU execution
is separately authorized. Resume caches bind data, weights, code and environment.
"""
import argparse
import importlib.metadata
import json
import platform
import random
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image

from .baseline import MANIFEST_SHA256, sha256, verify_checkpoints
from .config import parse_args
from .experiment_metrics import localization, summarize
from .pipeline import MammogramPipeline
from .prepare_data import list_images
from .tiling import TiledDetector, tile_windows


def atomic_json(path, payload):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(payload, indent=2, allow_nan=False), encoding='utf-8')
    temporary.replace(path)


def validation_manifest(path, expected_hash=MANIFEST_SHA256):
    if sha256(path) != expected_hash:
        raise ValueError('Manifest hash mismatch; use the frozen cleaned manifest')
    data = pd.read_csv(path, dtype={'image_uid': str, 'patient_id': str})
    columns = ['image_uid', 'patient_id', 'split', 'label', 'abnormality_type', 'x1', 'y1', 'x2', 'y2', 'W', 'H']
    if data.empty or data[columns].isna().any().any():
        raise ValueError('Empty manifest or missing values')
    if not set(data.split).issubset({'train', 'val', 'test'}) or not set(data.label).issubset({'benign', 'malignant'}):
        raise ValueError('Invalid split or label')
    if (data.groupby('patient_id').split.nunique() > 1).any():
        raise ValueError('Patient leakage')
    if (data.groupby('image_uid')[['patient_id', 'split', 'W', 'H']].nunique() > 1).any().any():
        raise ValueError('Conflicting image metadata')
    val = data.loc[data.split.eq('val')].copy()
    if val.empty or not set(val.abnormality_type).issubset({'mass', 'calc'}):
        raise ValueError('Missing validation or unknown lesion type')
    if ((val.x1 < 0) | (val.y1 < 0) | (val.x2 <= val.x1) | (val.y2 <= val.y1) |
        (val.x2 > val.W) | (val.y2 > val.H)).any():
        raise ValueError('Invalid annotation coordinates')
    # All image access downstream comes from this filtered frame, never test paths.
    return val


def inputs(args):
    manifest_path = args.prepared / 'manifest.csv'
    if getattr(args, 'cohort', 'original-v1') == 'corrected-v2':
        from .cohort_amendment import load_amendment, verify_original_bytes
        if args.corrected_manifest is None or args.fingerprints is None:
            raise ValueError('Corrected cohort requires versioned manifest and frozen source fingerprints')
        original, manifest, fingerprints, _, _ = load_amendment(manifest_path, args.fingerprints, args.corrected_manifest)
        verify_original_bytes(original, fingerprints, args.raw_root)
        manifest_path = args.corrected_manifest
    else:
        if getattr(args, 'corrected_manifest', None) is not None or getattr(args, 'fingerprints', None) is not None:
            raise ValueError('Amended inputs require explicit --cohort corrected-v2')
        manifest = validation_manifest(manifest_path)
        if (len(manifest), manifest.image_uid.nunique(), manifest.patient_id.nunique()) != (405, 355, 183):
            raise ValueError('Historical validation counts differ from 405 lesions / 355 images / 183 patients')
    weights = verify_checkpoints(args.artifact_root)
    images = []
    fingerprints = set()
    raw = (args.raw_root / 'jpeg').resolve()
    for uid, group in manifest.groupby('image_uid', sort=True):
        if Path(uid).name != uid or uid in {'.', '..'}:
            raise ValueError('Unsafe image UID')
        folder = (raw / uid).resolve()
        if not folder.is_relative_to(raw):
            raise ValueError('Image folder escapes raw JPEG root')
        # Same file selection as original preparation: first sorted JPEG/PNG.
        paths = list_images(folder)
        if not paths or not paths[0].resolve().is_relative_to(raw):
            raise FileNotFoundError('Missing or unsafe original validation image')
        path = paths[0]
        with Image.open(path) as im:
            w, h = im.size
        if (w, h) != (int(group.W.iloc[0]), int(group.H.iloc[0])):
            raise ValueError('Original image dimensions differ from annotation coordinates')
        digest = sha256(path)
        if digest in fingerprints:
            raise ValueError('Duplicate original image bytes within validation')
        fingerprints.add(digest)
        windows = tile_windows(w, h, args.tile_size, args.overlap)
        passes = 1 + sum(window != (0, 0, w, h) for window in windows)
        if passes > args.max_passes:
            raise ValueError('Pass budget exceeded before model loading')
        images.append({'uid': uid, 'path': path, 'sha256': digest, 'passes': passes, 'annotations': group})
    return manifest_path, weights, images


def identity(args, manifest_path, weights, images):
    root = Path(__file__).resolve().parents[2]
    source = {str(path.relative_to(root)): sha256(path) for path in sorted((root / 'src' / 'vision').glob('*.py'))}
    source.update({name: sha256(root / name) for name in ('pyproject.toml', 'uv.lock')})
    try:
        commit = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = 'unavailable'
    versions = {package: importlib.metadata.version(package)
                for package in ('torch', 'torchvision', 'ultralytics', 'numpy', 'opencv-python')}
    return {'experiment': '3d_corrected_validation_v2' if getattr(args, 'cohort', 'original-v1') == 'corrected-v2' else '3b_tiled_validation_v1',
            'cohort': getattr(args, 'cohort', 'original-v1'),
            'original_manifest_sha256': sha256(args.prepared / 'manifest.csv'),
            'source_fingerprints_sha256': sha256(args.fingerprints) if getattr(args, 'fingerprints', None) else None,
            'git_commit': commit, 'sources': source,
            'config_sha256': sha256(args.config), 'manifest_sha256': sha256(manifest_path),
            'weights': {key: sha256(path) for key, path in weights.items()},
            'images': [{'uid': im['uid'], 'sha256': im['sha256']} for im in images],
            'python': platform.python_version(), 'packages': versions,
            'settings': {'tile_size': args.tile_size, 'overlap': args.overlap, 'merge_iou': .7,
                         'imgsz': 1024, 'proposal_floor': .01, 'retained_confidence': .05,
                         'classifier_threshold': .36, 'max_lesions': 10, 'seed': 42,
                         'device': args.device, 'max_passes': args.max_passes},
            'training': False, 'final_test_image_access': False}


def open_run(out, provenance, resume):
    if out.exists():
        if not resume:
            raise ValueError('Output exists; choose a fresh run or explicitly --resume')
        if json.loads((out / 'identity.json').read_text()) != provenance:
            raise ValueError('Resume identity changed: code/config/data/environment/weights must match')
    else:
        if resume:
            raise ValueError('Cannot resume a missing run')
        out.mkdir(parents=True, exist_ok=False)
        atomic_json(out / 'identity.json', provenance)
        (out / 'pairs').mkdir()


def seed_inference():
    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False


def evaluate_image(pipe, path, annotations):
    if pipe.device.type == 'cuda':
        torch.cuda.synchronize(pipe.device)
        torch.cuda.reset_peak_memory_stats(pipe.device)
    start = time.perf_counter()
    result, _ = pipe.predict(path)
    if pipe.device.type == 'cuda':
        torch.cuda.synchronize(pipe.device)
    seconds = time.perf_counter() - start
    # Same top-ten selection and rounded outputs in BOTH arms; unlike archived
    # unrounded-wrapper metrics, compare only these freshly generated paired arms.
    lesions = [item for item in result['lesions'] if item['detection_confidence'] >= .05]
    return {'probability': max((item['malignancy_probability'] for item in lesions), default=0.0),
            'proposals': len(lesions), 'localization': localization(lesions, annotations),
            'seconds': seconds, 'peak_allocated_bytes': int(torch.cuda.max_memory_allocated(pipe.device))
            if pipe.device.type == 'cuda' else 0, 'lesions': lesions}


def completed_pairs(out, images):
    records = []
    for image in images:
        path = out / 'pairs' / (image['uid'] + '.json')
        if path.exists():
            record = json.loads(path.read_text())
            expected = str(image['annotations'].patient_id.iloc[0])
            if record['uid'] != image['uid'] or record['patient_id'] != expected:
                raise ValueError('Cached pair identity mismatch')
            records.append(record)
    return records


def report(out, images):
    records = completed_pairs(out, images)
    complete = len(records) == len(images)
    if not complete:
        atomic_json(out / 'status.json', {'status': 'partial', 'completed': len(records), 'expected': len(images)})
        return
    metrics = summarize(records)
    cohort = json.loads((out / 'identity.json').read_text()).get('cohort', 'original-v1')
    protocol = 'paired_raw_validation_corrected_v2' if cohort == 'corrected-v2' else 'paired_raw_validation_v1'
    metrics.update(status='validation_complete', protocol=protocol, training=False,
                   final_test_image_access=False,
                   interpretation='Development comparison, not independent generalization or clinical validation')
    atomic_json(out / 'metrics.json', metrics)
    atomic_json(out / 'status.json', {'status': 'complete', 'completed': len(records)})
    print(json.dumps({arm: {key: metrics[arm][key] for key in ('f1', 'auc', 'fp', 'fn', 'sensitivity', 'specificity')}
                      for arm in ('baseline', 'tiled')}, indent=2))
    print(metrics['decision'])


def execute(args):
    if args.tile_size <= 0 or not 0 <= args.overlap < 1 or args.max_passes <= 0 or args.max_minutes <= 0:
        raise ValueError('Invalid tile settings or resource budget')
    manifest_path, weights, images = inputs(args)
    provenance = identity(args, manifest_path, weights, images)
    if args.stage == 'preflight':
        print(json.dumps({'status': 'preflight_complete', 'images': len(images),
                          'candidate_passes': sum(im['passes'] for im in images),
                          'maximum_passes_per_image': max(im['passes'] for im in images),
                          'models_loaded': False, 'training': False, 'final_test_image_access': False}))
        return
    if args.stage == 'summarize':
        if json.loads((args.out / 'identity.json').read_text()) != provenance:
            raise ValueError('Summary identity mismatch')
        return report(args.out, images)
    open_run(args.out, provenance, args.resume)
    cached = {record['uid'] for record in completed_pairs(args.out, images)}
    if len(cached) == len(images):
        return report(args.out, images)
    if args.device.startswith('cuda') and not torch.cuda.is_available():
        raise RuntimeError('CUDA requested but unavailable; no CPU fallback')
    seed_inference()
    pipe = MammogramPipeline(weights['detector'], weights['classifier'], device=args.device, det_conf=.01)
    pipe.threshold = .36  # Experiment-specific setting, identical for both arms; checkpoint unchanged.
    detector = pipe.detector
    tiled = TiledDetector(detector, args.tile_size, args.overlap, max_passes=args.max_passes)
    runtime = {'device': str(pipe.device),
               'gpu': torch.cuda.get_device_name(pipe.device) if pipe.device.type == 'cuda' else None,
               'cuda': torch.version.cuda, 'deterministic_algorithms': True}
    runtime_path = args.out / 'runtime.json'
    if runtime_path.exists() and json.loads(runtime_path.read_text()) != runtime:
        raise ValueError('Resume GPU/runtime identity changed')
    atomic_json(runtime_path, runtime)
    start = time.perf_counter()
    warmed = set()
    for index, image in enumerate(images):
        if image['uid'] in cached:
            continue
        annotations = image['annotations']
        pair = {'uid': image['uid'], 'patient_id': str(annotations.patient_id.iloc[0]),
                'truth': int(annotations.label.eq('malignant').any())}
        # Alternate order to reduce systematic warm-cache/thermal timing bias.
        arms = [('baseline', detector), ('tiled', tiled)]
        if index % 2:
            arms.reverse()
        for arm, model in arms:
            pipe.detector = model
            if arm not in warmed:
                pipe.predict(image['path'])
                warmed.add(arm)
            pair[arm] = evaluate_image(pipe, image['path'], annotations)
        atomic_json(args.out / 'pairs' / (image['uid'] + '.json'), pair)
        with (args.out / 'progress.jsonl').open('a', encoding='utf-8') as log:
            log.write(json.dumps({'completed': len(cached) + 1, 'elapsed_seconds': time.perf_counter() - start}) + '\n')
        cached.add(image['uid'])
        if time.perf_counter() - start > args.max_minutes * 60:
            break  # Finish the current pair, then stop; no new experiment launches.
    verify_checkpoints(args.artifact_root)
    report(args.out, images)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared', type=Path, required=True)
    parser.add_argument('--raw-root', type=Path, required=True)
    parser.add_argument('--artifact-root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--stage', choices=['preflight', 'run', 'summarize'], default='preflight')
    parser.add_argument('--device', default='cpu')
    parser.add_argument('--tile-size', type=int, default=1024)
    parser.add_argument('--overlap', type=float, default=.25)
    parser.add_argument('--max-passes', type=int, default=64)
    parser.add_argument('--max-minutes', type=float, default=90)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--cohort', choices=['original-v1', 'corrected-v2'], default='original-v1')
    parser.add_argument('--corrected-manifest', type=Path)
    parser.add_argument('--fingerprints', type=Path)
    args = parse_args(parser)
    if args.config is None:
        parser.error('--config is required to record the experiment identity')
    try:
        execute(args)
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        parser.exit(2, f'Experiment stopped: {error}\n')


if __name__ == '__main__':
    main()
