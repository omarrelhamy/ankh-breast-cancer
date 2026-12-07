"""Strict training/validation crop provenance checks; never reads holdout pixels."""
import hashlib
from collections import defaultdict, deque
from pathlib import Path

import cv2
import pandas as pd

from .baseline import CHECKPOINTS, sha256
from .cohort_amendment import load_amendment
from .common import apply_clahe, load_gray, pad_box
from .prepare_data import list_images


def audit_crops(manifest, corrected, fingerprints, data, raw_root):
    """Match every saved crop to original annotations via the unchanged JPEG preparation."""
    if (manifest.groupby('patient_id').split.nunique() > 1).any():
        raise ValueError('Patient leakage across splits')
    if (manifest.groupby('image_uid')[['patient_id', 'split', 'W', 'H']].nunique() > 1).any().any():
        raise ValueError('Conflicting image metadata')
    development = manifest.loc[manifest.split.isin(['train', 'val'])]
    expected_val = manifest.loc[manifest.split.eq('val')]
    if not corrected.drop(columns='image_uid').equals(expected_val.drop(columns='image_uid')):
        raise ValueError('Corrected cohort changed lesion annotations')
    canonical = dict(zip(expected_val.index, corrected.image_uid))
    val_fingerprints = {x['uid']: x for x in fingerprints['images']}
    if set(val_fingerprints) != set(expected_val.image_uid):
        raise ValueError('Original validation fingerprint coverage changed')
    indexed = defaultdict(deque)
    crop_owners = {}
    crop_duplicates = 0
    for split in ['train', 'val']:
        root = data.resolve() / split
        if root.resolve() != root:
            raise ValueError('Split directory alias is not allowed')
        if {p.name for p in root.iterdir() if p.is_dir()} != {'benign', 'malignant'}:
            raise ValueError('Expected only benign/malignant crop classes')
        for label in ['benign', 'malignant']:
            for path in sorted((root / label).iterdir()):
                if not path.is_file() or path.suffix.lower() != '.jpg' or not path.resolve().is_relative_to(root):
                    raise ValueError('Unexpected or unsafe prepared crop')
                uid, ordinal = path.stem.rsplit('_', 1)
                if not ordinal.isdigit():
                    raise ValueError('Unexpected crop name')
                owner_rows = development.loc[development.image_uid.eq(uid)]
                if owner_rows.empty or set(owner_rows.split) != {split}:
                    raise ValueError('Crop UID/split differs from manifest')
                owner = (split, str(owner_rows.patient_id.iloc[0]), label)
                digest = sha256(path)
                if digest in crop_owners:
                    if crop_owners[digest] != owner:
                        raise ValueError('Duplicate crop bytes across patients/splits or conflicting labels')
                    crop_duplicates += 1
                crop_owners[digest] = owner
                indexed[(split, uid, label, digest)].append(path)
    raw_owners, raw_duplicates, crops, raw_records = {}, 0, {'train': [], 'val': []}, []
    pixel_owners = {}
    raw = (raw_root / 'jpeg').resolve()
    for uid, group in development.groupby('image_uid', sort=True):
        if Path(uid).name != uid or uid in {'.', '..'}:
            raise ValueError('Unsafe raw UID')
        folder = (raw / uid).resolve()
        if not folder.is_relative_to(raw):
            raise ValueError('Original UID escapes raw root')
        paths = list_images(folder)
        if not paths or not paths[0].resolve().is_relative_to(raw):
            raise FileNotFoundError('Missing or unsafe original development image')
        source = paths[0]
        digest = sha256(source)
        split, patient = str(group.split.iloc[0]), str(group.patient_id.iloc[0])
        owner = (split, patient)
        if digest in raw_owners:
            if raw_owners[digest] != owner:
                raise ValueError('Duplicate original bytes across patients or train/validation')
            raw_duplicates += 1
        raw_owners[digest] = owner
        if split == 'val':
            saved = val_fingerprints[uid]
            if saved['sha256'] != digest or saved['filename'] != source.name:
                raise ValueError('Original validation source identity changed')
        gray = load_gray(source)
        if gray.shape != (int(group.H.iloc[0]), int(group.W.iloc[0])):
            raise ValueError('Original dimensions differ from annotations')
        pixel_digest = hashlib.sha256(str(gray.shape).encode() + gray.tobytes()).hexdigest()
        if pixel_digest in pixel_owners and pixel_owners[pixel_digest] != owner:
            raise ValueError('Identical decoded original pixels across patients or train/validation')
        pixel_owners[pixel_digest] = owner
        enhanced = apply_clahe(gray)
        raw_records.append({'uid': uid, 'sha256': digest, 'pixel_sha256': pixel_digest, 'split': split})
        for index, row in group.iterrows():
            x1, y1, x2, y2 = pad_box([row.x1, row.y1, row.x2, row.y2], gray.shape[1], gray.shape[0], pad=.10)
            ok, encoded = cv2.imencode('.jpg', enhanced[y1:y2, x1:x2], [cv2.IMWRITE_JPEG_QUALITY, 95])
            if not ok:
                raise ValueError('Crop provenance encoding failed')
            expected = hashlib.sha256(encoded.tobytes()).hexdigest()
            matches = indexed[(split, uid, row.label, expected)]
            if not matches:
                raise ValueError('Prepared crop does not match original lesion label/geometry/JPEG bytes')
            path = matches.popleft()
            crops[split].append({'path': str(path.relative_to(data.resolve())), 'sha256': expected,
                                 'original_row_index': int(index), 'patient_id': patient,
                                 'image_uid': canonical[index] if split == 'val' else uid,
                                 'label': row.label, 'abnormality_type': row.abnormality_type})
    if any(indexed.values()):
        raise ValueError('Extra prepared crops not represented by original annotations')
    return {'crops': crops, 'original_images': raw_records, 'same_patient_raw_aliases': raw_duplicates,
            'same_patient_same_label_crop_duplicates': crop_duplicates,
            'test_image_access': False, 'cross_split_exact_byte_duplicates': 0,
            'cross_split_identical_pixel_duplicates': 0}


def verified_inputs(args):
    original = args.prepared / 'manifest.csv'
    val, corrected, fingerprints, _, _ = load_amendment(original, args.fingerprints, args.corrected_manifest)
    if sha256(args.baseline) != CHECKPOINTS['classifier'][1]:
        raise ValueError('Original classifier checkpoint hash mismatch')
    manifest = pd.read_csv(original, dtype={'image_uid': str, 'patient_id': str})
    train = manifest.loc[manifest.split.eq('train')]
    if len(train) != 2375 or train.patient_id.nunique() != 1034 or train.label.value_counts().to_dict() != {'benign': 1400, 'malignant': 975}:
        raise ValueError('Historical training cohort changed')
    report = audit_crops(manifest, corrected, fingerprints, args.prepared / 'classifier', args.raw_root)
    report.update(original_manifest_sha256=sha256(original), corrected_manifest_sha256=sha256(args.corrected_manifest),
                  fingerprints_sha256=sha256(args.fingerprints), baseline_sha256=sha256(args.baseline))
    return report
