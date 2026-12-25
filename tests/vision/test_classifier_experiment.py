"""Synthetic provenance, scientific-control and execution-boundary tests."""

import argparse
import copy
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import pytest

from vision.baseline import sha256
from vision.classifier_data import audit_crops
from vision.classifier_experiment import compare, execute, open_experiment
from vision.common import apply_clahe, pad_box


def synthetic_inputs(tmp_path):
    raw, data = tmp_path / 'raw', tmp_path / 'classifier'
    rows, fingerprints = [], []
    for split, uid, patient, value in [
        ('train', 'train-source', 'train-patient', 20),
        ('val', 'val-source', 'val-patient', 180),
    ]:
        for label in ['benign', 'malignant']:
            (data / split / label).mkdir(parents=True)
        folder = raw / 'jpeg' / uid
        folder.mkdir(parents=True)
        gray = np.full((100, 100), value, np.uint8)
        cv2.imwrite(str(folder / 'original.png'), gray)
        label = 'benign' if split == 'train' else 'malignant'
        rows.append(
            dict(
                split=split,
                image_uid=uid,
                patient_id=patient,
                label=label,
                abnormality_type='calc',
                x1=20,
                y1=20,
                x2=80,
                y2=80,
                W=100,
                H=100,
            )
        )
        x1, y1, x2, y2 = pad_box([20, 20, 80, 80], 100, 100)
        cv2.imwrite(
            str(data / split / label / f'{uid}_3.jpg'), apply_clahe(gray)[y1:y2, x1:x2], [cv2.IMWRITE_JPEG_QUALITY, 95]
        )
        if split == 'val':
            fingerprints.append({'uid': uid, 'filename': 'original.png', 'sha256': sha256(folder / 'original.png')})
    manifest = pd.DataFrame(rows)
    return raw, data, manifest, {'images': fingerprints}


def test_crop_audit_uses_annotation_geometry_not_crop_number_and_never_reads_test(tmp_path):
    raw, data, manifest, fp = synthetic_inputs(tmp_path)
    # A skipped historical annotation can leave a crop numbering gap (_3). The manifest row still matches.
    (data / 'test').mkdir()
    (data / 'test' / 'forbidden.jpg').write_bytes(b'must not read')
    result = audit_crops(manifest, manifest[manifest.split.eq('val')], fp, data, raw)
    assert len(result['crops']['train']) == len(result['crops']['val']) == 1
    assert result['crops']['val'][0]['label'] == 'malignant'
    assert result['test_image_access'] is False
    assert result['crops']['val'][0]['path'].endswith('_3.jpg')


def test_wrong_crop_bytes_or_lesion_labels_fail_closed(tmp_path):
    raw, data, manifest, fp = synthetic_inputs(tmp_path)
    path = data / 'val/malignant/val-source_3.jpg'
    path.write_bytes(b'incorrect')
    with pytest.raises(ValueError, match='does not match'):
        audit_crops(manifest, manifest[manifest.split.eq('val')], fp, data, raw)


def test_cross_split_original_alias_rejected_even_if_patient_ids_disjoint(tmp_path):
    raw, data, manifest, fp = synthetic_inputs(tmp_path)
    source = raw / 'jpeg/train-source/original.png'
    alias = raw / 'jpeg/val-source/original.png'
    alias.write_bytes(source.read_bytes())
    fp['images'][0]['sha256'] = sha256(alias)
    with pytest.raises(ValueError, match='original bytes across'):
        audit_crops(manifest, manifest[manifest.split.eq('val')], fp, data, raw)


def test_training_requires_cuda_and_rejects_multifactor_change(tmp_path, monkeypatch):
    import torch

    args = argparse.Namespace(weight_decay=0.001, stage='train', device='cuda:0')
    monkeypatch.setattr(torch.cuda, 'is_available', lambda: False)
    with pytest.raises(RuntimeError, match='no CPU fallback'):
        execute(args)
    args.weight_decay = 0.01
    with pytest.raises(ValueError, match='no sweep'):
        execute(args)


def test_one_training_claim_and_resume_identity_guards(tmp_path):
    out = tmp_path / 'run'
    identity = {'fixed_data_and_code': True}
    open_experiment(out, identity, False)
    with pytest.raises(ValueError, match='claimed'):
        open_experiment(out, identity, False)
    with pytest.raises(ValueError, match='identity'):
        open_experiment(out, {'changed': True}, True)
    (out / 'training').mkdir()
    (out / 'training/last.pt').write_bytes(b'synthetic')
    open_experiment(out, identity, True)
    (out / 'training_complete.json').write_text('{}')
    with pytest.raises(ValueError, match='completed'):
        open_experiment(out, identity, True)


def test_paired_comparison_is_crop_level_and_patient_clustered():
    baseline = {
        'truth': [0, 1, 0, 1],
        'probability': [0.2, 0.3, 0.2, 0.8],
        'threshold': 0.44,
        'wall_seconds': 1.0,
        'checkpoint_sha256': 'baseline',
        'rows': [
            {'patient_id': p, 'abnormality_type': kind}
            for p, kind in [('p1', 'calc'), ('p1', 'calc'), ('p2', 'mass'), ('p2', 'mass')]
        ],
    }
    candidate = copy.deepcopy(baseline)
    candidate.update(probability=[0.2, 0.8, 0.2, 0.8], checkpoint_sha256='candidate', threshold=0.5)
    result = compare(baseline, candidate, replicates=20)
    assert result['baseline']['fixed_0_44']['n'] == 4
    assert result['candidate']['fixed_0_44']['threshold'] == 0.44
    assert result['candidate']['selected_validation_threshold']['threshold'] == 0.5
    assert result['patient_bootstrap']['patients'] == 2
    candidate['rows'][0]['patient_id'] = 'changed'
    with pytest.raises(ValueError, match='cohort changed'):
        compare(baseline, candidate, replicates=2)


def test_validation_loss_logging_preserves_predictions_and_rng():
    import torch
    from torch import nn
    from torch.utils.data import TensorDataset, DataLoader
    from vision.train_classifier import predict
    from vision.losses import BinaryFocalLoss

    model = nn.Linear(2, 1)
    dataset = TensorDataset(torch.ones(4, 2), torch.tensor([0, 1, 0, 1]))
    torch.manual_seed(42)
    p1, y1 = predict(model, DataLoader(dataset, batch_size=2), 'cpu')
    state = torch.get_rng_state().clone()
    torch.manual_seed(42)
    p2, y2, loss = predict(model, DataLoader(dataset, batch_size=2), 'cpu', BinaryFocalLoss())
    np.testing.assert_array_equal(p1, p2)
    np.testing.assert_array_equal(y1, y2)
    assert torch.equal(state, torch.get_rng_state()) and np.isfinite(loss)


def test_driver_runs_one_controlled_recipe_and_writes_paired_report(tmp_path, monkeypatch):
    import torch
    from vision import classifier_experiment as exp

    args = argparse.Namespace(
        weight_decay=0.001,
        stage='train',
        device='cuda:0',
        out=tmp_path / 'run',
        prepared=tmp_path / 'data',
        baseline=tmp_path / 'original.pt',
        resume=False,
    )
    rows = [
        {'patient_id': p, 'abnormality_type': kind}
        for p, kind in [('p1', 'calc'), ('p1', 'calc'), ('p2', 'mass'), ('p2', 'mass')]
    ]
    baseline = {
        'truth': [0, 1, 0, 1],
        'probability': [0.2, 0.3, 0.2, 0.8],
        'threshold': 0.44,
        'wall_seconds': 1.0,
        'checkpoint_sha256': 'original',
        'rows': rows,
    }
    candidate = copy.deepcopy(baseline)
    candidate['probability'] = [0.2, 0.8, 0.2, 0.8]
    monkeypatch.setattr(exp, 'verified_inputs', lambda a: {'synthetic': True})
    monkeypatch.setattr(exp, 'identity', lambda a, b: {'same': True})
    monkeypatch.setattr(exp, 'crop_predictions', lambda path, a, b: baseline if path == args.baseline else candidate)
    actual = exp.classification
    calls = []

    def metrics(truth, probability, threshold):
        calls.append(1)
        # The baseline-anchor guard is exercised independently of the synthetic metric population.
        return (
            {'f1': 0.726790450928382, 'auc': 0.8350187734668335}
            if len(calls) == 1
            else actual(truth, probability, threshold)
        )

    monkeypatch.setattr(exp, 'classification', metrics)
    monkeypatch.setattr(torch.cuda, 'is_available', lambda: True)
    monkeypatch.setattr(torch.cuda, 'get_device_name', lambda i: 'synthetic-device')
    monkeypatch.setattr(torch.cuda, 'reset_peak_memory_stats', lambda: None)
    monkeypatch.setattr(torch.cuda, 'synchronize', lambda: None)
    monkeypatch.setattr(torch.cuda, 'max_memory_allocated', lambda: 0)
    monkeypatch.setattr(torch, 'use_deterministic_algorithms', lambda flag: None)
    recipes = []

    def fake_train(argv):
        recipes.append(argv)
        folder = args.out / 'training'
        folder.mkdir()
        (folder / 'best.pt').write_bytes(b'synthetic-candidate')

    monkeypatch.setattr(exp.training, 'main', fake_train)
    exp.execute(args)
    assert len(recipes) == 1
    recipe = dict(zip(recipes[0][::2], recipes[0][1::2]))
    assert recipe['--weight-decay'] == '0.001' and recipe['--lr'] == '0.0001'
    assert recipe['--epochs'] == '30' and recipe['--patience'] == '8'
    assert recipe['--batch'] == '16' and recipe['--workers'] == '2' and recipe['--seed'] == '42'
    report = json.loads((args.out / 'comparison.json').read_text())
    assert report['candidate']['fixed_0_44']['n'] == 4
    with pytest.raises(ValueError, match='completed'):
        exp.execute(args)
    assert len(recipes) == 1


def test_identical_pixels_with_different_file_bytes_are_rejected(tmp_path):
    from PIL import Image, PngImagePlugin

    raw, data, manifest, fp = synthetic_inputs(tmp_path)
    source = raw / 'jpeg/train-source/original.png'
    alias = raw / 'jpeg/val-source/original.png'
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text('synthetic', 'different header')
    with Image.open(source) as image:
        image.save(alias, pnginfo=metadata)
    assert sha256(source) != sha256(alias)
    fp['images'][0]['sha256'] = sha256(alias)
    with pytest.raises(ValueError, match='Identical decoded original pixels'):
        audit_crops(manifest, manifest[manifest.split.eq('val')], fp, data, raw)
