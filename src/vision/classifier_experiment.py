"""One B4 weight-decay experiment. Default stage audits data; training requires CUDA.

Reuses the original trainer. No automatic sweep, restarts or holdout image access.
"""

import argparse
import contextlib
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader
from torchvision.datasets import ImageFolder

from . import train_classifier as training
from .baseline import sha256
from .classifier_data import verified_inputs
from .cls_utils import CLASS_NAMES, build_model, eval_transform
from .config import parse_args
from .experiment_metrics import classification
from .tiled_experiment import atomic_json


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def identity(args, audit):
    root = Path(__file__).resolve().parents[2]
    source = {str(p.relative_to(root)): sha256(p) for p in sorted((root / 'src' / 'vision').glob('*.py'))}
    source.update({name: sha256(root / name) for name in ['pyproject.toml', 'uv.lock']})
    return {
        'experiment': '4a_b4_weight_decay_v1',
        'data': audit,
        'code': source,
        'config_sha256': sha256(args.config),
        'python': platform.python_version(),
        'packages': {
            name: importlib.metadata.version(name)
            for name in ['torch', 'torchvision', 'numpy', 'pandas', 'opencv-python']
        },
        'git_commit': subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip(),
        'device': args.device,
        'settings': {
            'weight_decay': 0.001,
            'lr': 0.0001,
            'epochs': 30,
            'patience': 8,
            'batch': 16,
            'workers': 2,
            'seed': 42,
            'gamma': 2.0,
            'alpha': 'auto',
            'freeze_epochs': 2,
            'img_size': 380,
            'pretraining': 'IMAGENET1K_V1',
            'dropout': 0.4,
        },
    }


def crop_predictions(checkpoint, args, audit):
    state = torch.load(checkpoint, map_location='cpu', weights_only=True)
    if state['class_names'] != CLASS_NAMES or state['img_size'] != 380:
        raise ValueError('Checkpoint architecture/class/transform identity mismatch')
    model = build_model(pretrained=False).to(args.device)
    model.load_state_dict(state['model'])
    dataset = ImageFolder(args.prepared / 'classifier/val', transform=eval_transform())
    lookup = {item['path']: item for item in audit['crops']['val']}
    rows = []
    for path, label in dataset.samples:
        key = str(Path(path).relative_to((args.prepared / 'classifier').resolve()))
        row = lookup[key]
        if row['label'] != CLASS_NAMES[label]:
            raise ValueError('Validation crop class order mismatch')
        rows.append(row)
    torch.cuda.synchronize()
    start = time.perf_counter()
    probability, truth = training.predict(model, DataLoader(dataset, batch_size=16, num_workers=2), args.device)
    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start
    del model
    torch.cuda.empty_cache()
    return {
        'probability': probability.tolist(),
        'truth': truth.tolist(),
        'rows': rows,
        'threshold': float(state['threshold']),
        'wall_seconds': elapsed,
        'checkpoint_sha256': sha256(checkpoint),
    }


def compare(baseline, candidate, replicates=1000):
    if baseline['rows'] != candidate['rows'] or baseline['truth'] != candidate['truth']:
        raise ValueError('Paired crop comparison cohort changed')
    report = {}
    for name, result in [('baseline', baseline), ('candidate', candidate)]:
        labels = np.asarray(result['truth'])
        probabilities = np.asarray(result['probability'])
        subtypes = np.array([row['abnormality_type'] for row in result['rows']])
        report[name] = {
            'fixed_0_44': classification(labels, probabilities, 0.44),
            'selected_validation_threshold': classification(labels, probabilities, result['threshold']),
            'wall_seconds': result['wall_seconds'],
            'checkpoint_sha256': result['checkpoint_sha256'],
            'by_type': {
                kind: classification(labels[subtypes == kind], probabilities[subtypes == kind], 0.44)
                for kind in ['calc', 'mass']
            },
        }
    patients = np.array([row['patient_id'] for row in baseline['rows']])
    clusters = {patient: np.flatnonzero(patients == patient) for patient in sorted(set(patients))}
    rng = np.random.default_rng(42)
    differences = []
    from sklearn.metrics import f1_score

    for _ in range(replicates):
        indices = np.concatenate([clusters[p] for p in rng.choice(list(clusters), len(clusters), replace=True)])
        truth = np.array(baseline['truth'])[indices]
        differences.append(
            f1_score(truth, np.array(candidate['probability'])[indices] >= 0.44, zero_division=0)
            - f1_score(truth, np.array(baseline['probability'])[indices] >= 0.44, zero_division=0)
        )
    interval = np.percentile(differences, [2.5, 97.5]).tolist()
    b, c = report['baseline']['fixed_0_44'], report['candidate']['fixed_0_44']
    gates = {
        'f1_gain_at_least_0_01': c['f1'] >= b['f1'] + 0.01,
        'auc_drop_at_most_0_01': c['auc'] >= b['auc'] - 0.01,
        'calcification_f1_not_worse': report['candidate']['by_type']['calc']['f1']
        >= report['baseline']['by_type']['calc']['f1'],
        'paired_interval_positive': interval[0] > 0,
    }
    report.update(
        patient_bootstrap={
            'patients': len(clusters),
            'replicates': replicates,
            'seed': 42,
            'fixed_threshold': 0.44,
            'f1_delta_95_percentile': interval,
            'validation_selection_bias_removed': False,
        },
        acceptance_gates=gates,
        decision='candidate_for_future_pipeline_validation' if all(gates.values()) else 'reject_or_inconclusive',
        clinical_validation=False,
        holdout_image_access=False,
        f1_0_89_objective_met=c['f1'] >= 0.89,
    )
    return report


def open_experiment(out, expected, resume):
    if out.exists():
        if json.loads((out / 'identity.json').read_text()) != expected:
            raise ValueError('Experiment identity changed; data/code/config/environment must match')
    else:
        if resume:
            raise ValueError('Cannot resume a missing run')
        out.mkdir(parents=True)
        atomic_json(out / 'identity.json', expected)
    if (out / 'training_complete.json').exists():
        raise ValueError('Bounded training already completed; no second training run')
    claim = out / 'training_claim.json'
    if claim.exists():
        if not resume or not (out / 'training/last.pt').is_file():
            raise ValueError('Training already claimed; only an interrupted last.pt may resume')
    else:
        if resume:
            raise ValueError('No interrupted training to resume')
        with claim.open('x') as stream:
            json.dump({'identity_sha256': digest(expected), 'training_runs_authorized': 1}, stream)


class Tee:
    def __init__(self, file):
        self.file = file

    def write(self, text):
        self.file.write(text)
        sys.__stdout__.write(text)
        self.flush()

    def flush(self):
        self.file.flush()
        sys.__stdout__.flush()


def execute(args):
    if args.weight_decay != 0.001:
        raise ValueError('This experiment changes weight decay to 1e-3 only; no sweep')
    if args.stage != 'preflight' and (args.device != 'cuda:0' or not torch.cuda.is_available()):
        raise RuntimeError('Experiment training/evaluation requires verified CUDA; no CPU fallback')
    audit = verified_inputs(args)
    expected = identity(args, audit)
    if args.stage == 'preflight':
        if args.out.exists():
            raise ValueError('Preflight needs a fresh output directory')
        args.out.mkdir(parents=True)
        atomic_json(args.out / 'identity.json', expected)
        atomic_json(
            args.out / 'preflight.json',
            {
                'status': 'passed',
                'train_crops': len(audit['crops']['train']),
                'val_crops': len(audit['crops']['val']),
                'test_image_access': False,
            },
        )
        print('Verified original train/val crop bytes, labels, lineage, splits and baseline checkpoint')
        return
    if args.stage == 'train':
        open_experiment(args.out, expected, args.resume)
        device = {
            'gpu': torch.cuda.get_device_name(0),
            'cuda': torch.version.cuda,
            'cudnn': torch.backends.cudnn.version(),
            'torch': torch.__version__,
        }
        runtime = args.out / 'runtime.json'
        if runtime.exists() and json.loads(runtime.read_text()) != device:
            raise ValueError('Resume GPU runtime identity changed')
        atomic_json(runtime, device)
        if not args.resume:
            baseline = crop_predictions(args.baseline, args, audit)
            anchor = classification(baseline['truth'], baseline['probability'], 0.44)
            if abs(anchor['f1'] - 0.726790450928382) > 1e-6 or abs(anchor['auc'] - 0.8350187734668335) > 1e-6:
                raise ValueError('Baseline replay drift; do not train until crop/environment discrepancy is resolved')
            atomic_json(args.out / 'baseline_predictions.json', baseline)
            atomic_json(
                args.out / 'baseline_verified.json',
                {'predictions_sha256': sha256(args.out / 'baseline_predictions.json')},
            )
        # Only the optimizer regularization factor changes; original initialization/budget/sampling retained.
        argv = [
            '--data',
            str(args.prepared / 'classifier'),
            '--out',
            str(args.out / 'training'),
            '--epochs',
            '30',
            '--batch',
            '16',
            '--lr',
            '0.0001',
            '--gamma',
            '2.0',
            '--alpha',
            'auto',
            '--freeze-epochs',
            '2',
            '--workers',
            '2',
            '--patience',
            '8',
            '--seed',
            '42',
            '--weight-decay',
            str(args.weight_decay),
            '--data-identity',
            digest(expected),
        ]
        if args.resume:
            argv += ['--resume', str(args.out / 'training/last.pt')]
        training.seed_all(42)
        torch.backends.cudnn.benchmark = False
        torch.use_deterministic_algorithms(True)
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        with (args.out / 'training.log').open('a', encoding='utf-8') as log, contextlib.redirect_stdout(Tee(log)):
            training.main(argv)
        torch.cuda.synchronize()
        atomic_json(
            args.out / 'training_complete.json',
            {
                'session_wall_seconds': time.perf_counter() - start,
                'peak_allocated_bytes': torch.cuda.max_memory_allocated(),
                'candidate_sha256': sha256(args.out / 'training/best.pt'),
                'training_runs': 1,
            },
        )
    else:
        if json.loads((args.out / 'identity.json').read_text()) != expected:
            raise ValueError('Evaluation identity changed')
    if not (args.out / 'training_complete.json').is_file():
        raise ValueError('No completed bounded training to evaluate')
    metrics_path = args.out / 'comparison.json'
    if metrics_path.exists():
        raise ValueError('Comparison already exists; no result overwrite')
    if (
        sha256(args.out / 'baseline_predictions.json')
        != json.loads((args.out / 'baseline_verified.json').read_text())['predictions_sha256']
    ):
        raise ValueError('Saved baseline predictions changed')
    if (
        sha256(args.out / 'training/best.pt')
        != json.loads((args.out / 'training_complete.json').read_text())['candidate_sha256']
    ):
        raise ValueError('Candidate checkpoint changed after training')
    candidate = crop_predictions(args.out / 'training/best.pt', args, audit)
    baseline = json.loads((args.out / 'baseline_predictions.json').read_text())
    atomic_json(args.out / 'candidate_predictions.json', candidate)
    result = compare(baseline, candidate)
    atomic_json(metrics_path, result)
    print(result['decision'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared', type=Path, required=True)
    parser.add_argument('--raw-root', type=Path, required=True)
    parser.add_argument('--corrected-manifest', type=Path, required=True)
    parser.add_argument('--fingerprints', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--stage', choices=['preflight', 'train', 'evaluate'], default='preflight')
    parser.add_argument('--weight-decay', type=float, default=0.001)
    parser.add_argument('--device', choices=['cuda:0'], default='cuda:0')
    parser.add_argument('--resume', action='store_true')
    args = parse_args(parser)
    if args.config is None:
        parser.error('Versioned --config required')
    # Normalize paths for both ImageFolder ordering/lineage and strict resume identity.
    for key in ['prepared', 'raw_root', 'corrected_manifest', 'fingerprints', 'baseline', 'out', 'config']:
        setattr(args, key, getattr(args, key).resolve())
    try:
        execute(args)
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        parser.exit(2, f'Classifier experiment stopped: {error}\n')


if __name__ == '__main__':
    main()
