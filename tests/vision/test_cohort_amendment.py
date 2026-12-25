import copy
import json
from pathlib import Path

import pandas as pd
from PIL import Image
import pytest

from vision.baseline import sha256
from vision.cohort_amendment import reconcile, verify_original_bytes


def cohort():
    frame = pd.DataFrame(
        [
            dict(
                split='val',
                image_uid='z-alias',
                patient_id='synthetic',
                label='benign',
                abnormality_type='mass',
                x1=1,
                y1=1,
                x2=3,
                y2=3,
                W=10,
                H=10,
            ),
            dict(
                split='val',
                image_uid='a-alias',
                patient_id='synthetic',
                label='malignant',
                abnormality_type='calc',
                x1=5,
                y1=5,
                x2=8,
                y2=8,
                W=10,
                H=10,
            ),
        ]
    )
    fingerprints = {
        'images': [{'uid': uid, 'sha256': 'a' * 64, 'filename': 'original.png'} for uid in ['z-alias', 'a-alias']]
    }
    return frame, fingerprints


def test_union_retains_each_annotation_and_reconciles_image_truth():
    frame, fingerprints = cohort()
    original = frame.copy(deep=True)
    corrected, audit = reconcile(frame, fingerprints)
    pd.testing.assert_frame_equal(frame, original)
    pd.testing.assert_frame_equal(corrected.drop(columns='image_uid'), frame.drop(columns='image_uid'))
    assert list(corrected.image_uid) == ['a-alias', 'a-alias']
    assert audit['lesions'] == 2 and audit['unique_images'] == 1 and audit['patients'] == 1
    assert audit['malignant_images'] == 1 and audit['benign_images'] == 0
    assert audit['duplicate_groups'][0]['label_conflict_resolved_by_union'] is True
    # Neither the benign lesion nor the malignant lesion gets relabeled.
    assert list(corrected.label) == ['benign', 'malignant']


@pytest.mark.parametrize(
    'mutation,error',
    [
        ('patient', 'patient'),
        ('dimensions', 'coordinate'),
        ('same-box', 'conflicting'),
        ('test-split', 'validation'),
        ('missing-fingerprint', 'coverage'),
    ],
)
def test_fail_closed_on_invalid_reconciliation(mutation, error):
    frame, fingerprints = cohort()
    if mutation == 'patient':
        frame.loc[0, 'patient_id'] = 'different'
    if mutation == 'dimensions':
        frame.loc[0, 'W'] = 11
    if mutation == 'same-box':
        frame.loc[0, ['x1', 'y1', 'x2', 'y2']] = [5, 5, 8, 8]
    if mutation == 'test-split':
        frame.loc[0, 'split'] = 'test'
    if mutation == 'missing-fingerprint':
        fingerprints['images'].pop()
    with pytest.raises(ValueError, match=error):
        reconcile(frame, fingerprints)


def test_rehashes_every_alias_even_the_noncanonical_one(tmp_path):
    frame, fingerprints = cohort()
    for record in fingerprints['images']:
        folder = tmp_path / 'jpeg' / record['uid']
        folder.mkdir(parents=True)
        Image.new('L', (10, 10), color=20).save(folder / record['filename'])
        record['sha256'] = sha256(folder / record['filename'])
    verify_original_bytes(frame, fingerprints, tmp_path)
    # The lexicographically noncanonical alias still must be checked, never silently discarded.
    (tmp_path / 'jpeg/z-alias/original.png').write_bytes(b'changed')
    with pytest.raises(ValueError, match='bytes'):
        verify_original_bytes(frame, fingerprints, tmp_path)


def test_missing_alias_stops_preflight(tmp_path):
    frame, fingerprints = cohort()
    with pytest.raises(FileNotFoundError):
        verify_original_bytes(frame, fingerprints, tmp_path)


def test_original_mode_duplicate_guard_is_not_relaxed(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from vision import tiled_experiment as experiment

    rows = []
    for i in range(405):
        uid_index = i % 355
        rows.append(
            dict(
                split='val',
                image_uid=f'image-{uid_index:03}',
                patient_id=f'p-{uid_index % 183}',
                label='benign',
                abnormality_type='mass',
                x1=1,
                y1=1,
                x2=3,
                y2=3,
                W=10,
                H=10,
            )
        )
    frame = pd.DataFrame(rows)
    for i in [0, 1]:
        folder = tmp_path / 'jpeg' / f'image-{i:03}'
        folder.mkdir(parents=True)
        Image.new('L', (10, 10), color=20).save(folder / 'original.png')
    monkeypatch.setattr(experiment, 'validation_manifest', lambda path: frame)
    monkeypatch.setattr(experiment, 'verify_checkpoints', lambda root: {})
    args = SimpleNamespace(
        prepared=tmp_path,
        raw_root=tmp_path,
        artifact_root=tmp_path,
        tile_size=1024,
        overlap=0.25,
        max_passes=64,
        cohort='original-v1',
    )
    with pytest.raises(ValueError, match='Duplicate original image bytes'):
        experiment.inputs(args)
