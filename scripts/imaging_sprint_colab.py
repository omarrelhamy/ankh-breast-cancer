"""Private Colab orchestration: maintained development-only experiments, no holdout pixels."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path('/content/drive/MyDrive/Ankh_Grad_Project')
REPO = Path('/content/ankh-imaging-sprint-20261122')
WORK = Path('/content/ankh_imaging_sprint_inputs')
EVID = ROOT / 'evaluation/imaging_sprint_20261122_v1'
PREP = WORK / 'prepared'
RAW = WORK / 'raw_validation'
OLD = ROOT / 'evaluation/task3d_tiled_450dff8_v1'
FP = OLD / 'original_validation_fingerprints.json'
CORRECTED = EVID / 'validation_manifest_v2.csv'
ENV = dict(os.environ, PYTHONPATH=str(REPO), CUBLAS_WORKSPACE_CONFIG=':4096:8', OMP_NUM_THREADS='2')

def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def run(*args):
    print('RUN', *map(str, args), flush=True)
    subprocess.run(list(map(str, args)), cwd=REPO, env=ENV, check=True)

def config(path, values):
    payload = '[options]\n' + ''.join(k + ' = ' + json.dumps(str(v) if isinstance(v, Path) else v) + '\n' for k, v in values.items())
    if path.exists():
        assert path.read_text() == payload, 'Config must not change'
    else:
        with path.open('x') as stream:
            stream.write(payload)

def common():
    EVID.mkdir(parents=True, exist_ok=True)
    PREP.mkdir(parents=True, exist_ok=True)
    source = ROOT / '02_Data_and_Audit/task3d_original_validation_v1/manifest.csv'
    assert digest(source) == 'c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925'
    shutil.copyfile(source, PREP / 'manifest.csv')
    from vision.baseline import verify_checkpoints
    from vision.cohort_amendment import load_amendment
    verify_checkpoints(ROOT)
    _, _, _, audit, payload = load_amendment(PREP / 'manifest.csv', FP)
    if CORRECTED.exists():
        assert CORRECTED.read_bytes() == payload
    else:
        with CORRECTED.open('xb') as stream:
            stream.write(payload)
    print('METADATA_AND_WEIGHTS_VERIFIED', audit['lesions'], audit['unique_images'], audit['patients'], flush=True)

def tiled():
    common()
    marker = EVID / 'gpu_tests_passed.json'
    if not marker.exists():
        run(sys.executable, '-m', 'compileall', '-q', 'vision')
        run(sys.executable, '-m', 'pytest', '-q')
        marker.write_text(json.dumps({'tests_command_succeeded': True, 'holdout_pixels_read': False}))
    fingerprints = json.loads(FP.read_text())['images']
    source = ROOT / '02_Data_and_Audit/task3d_original_validation_v1/jpeg'
    for i, row in enumerate(fingerprints):
        src = source / row['uid'] / row['filename']
        assert digest(src) == row['sha256']
        dst = RAW / 'jpeg' / row['uid'] / row['filename']
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copyfile(src, dst)
        assert digest(dst) == row['sha256']
        if (i + 1) % 50 == 0:
            print('VALIDATION_STAGED', i + 1, '/355', flush=True)
    cfg = EVID / 'tiled.toml'
    out = EVID / 'tiled'
    config(cfg, dict(prepared=PREP, raw_root=RAW, artifact_root=ROOT,
        corrected_manifest=CORRECTED, fingerprints=FP, cohort='corrected-v2', out=out,
        stage='preflight', device='cuda:0', tile_size=1024, overlap=.25, max_passes=64, max_minutes=90))
    run(sys.executable, '-m', 'vision.tiled_experiment', '--config', cfg, '--stage', 'preflight')
    command = [sys.executable, '-m', 'vision.tiled_experiment', '--config', cfg, '--stage', 'run']
    if out.exists():
        command += ['--resume']
    run(*command)
    status = json.loads((out / 'status.json').read_text())
    print('TILED_STATUS', json.dumps(status), flush=True)

def classifier():
    common()
    archive = ROOT / 'prepared_data_clean_v1.zip'
    assert digest(archive) == 'd31a66f8bb5b52cd3c2025093d409c062fdd2f1abb54006737db8d17f3b2edb6'
    extracted = 0
    with zipfile.ZipFile(archive) as source:
        for item in source.infolist():
            path = Path(item.filename)
            parts = path.parts
            if 'classifier' not in parts:
                continue
            index = parts.index('classifier')
            relative = Path(*parts[index:])
            if len(relative.parts) < 3 or relative.parts[1] not in {'train', 'val'} or item.is_dir():
                continue
            target = PREP / relative
            assert target.resolve().is_relative_to(PREP.resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                with source.open(item) as src, target.open('xb') as dst:
                    shutil.copyfileobj(src, dst)
            extracted += 1
    assert extracted == 2780, ('Unexpected development crop count', extracted)
    print('DEVELOPMENT_CROPS_STAGED', extracted, 'HOLDOUT_EXTRACTED', False, flush=True)
    raw = Path('/kaggle/input/cbis-ddsm-breast-cancer-image-dataset')
    if not (raw / 'jpeg').exists():
        import kagglehub
        raw = Path(kagglehub.dataset_download('awsaf49/cbis-ddsm-breast-cancer-image-dataset'))
    assert (raw / 'jpeg').is_dir()
    print('ORIGINAL_DEVELOPMENT_SOURCE_AVAILABLE', str(raw), flush=True)
    cfg = EVID / 'classifier.toml'
    out = EVID / 'classifier'
    config(cfg, dict(prepared=PREP, raw_root=raw, corrected_manifest=CORRECTED,
        fingerprints=FP, baseline=ROOT / 'classifier/efficientnet_b4_baseline_v1/best.pt',
        out=out, stage='preflight', weight_decay=.001, device='cuda:0'))
    if not out.exists():
        run(sys.executable, '-m', 'vision.classifier_experiment', '--config', cfg, '--stage', 'preflight')
    command = [sys.executable, '-m', 'vision.classifier_experiment', '--config', cfg, '--stage', 'train']
    if (out / 'training_claim.json').exists():
        command += ['--resume']
    run(*command)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['tiled', 'classifier'])
    args = parser.parse_args()
    assert subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', 'HEAD'], text=True).strip() == '2e0cca40d80511967f34c1a006ce07aa398cb3e5'
    import torch
    assert torch.cuda.is_available(), 'Verified CUDA required; no CPU fallback'
    print('GPU', torch.cuda.get_device_name(0), 'TORCH', torch.__version__, flush=True)
    {'tiled': tiled, 'classifier': classifier}[args.stage]()
