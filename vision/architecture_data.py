"""Load the frozen development cohort and its paired local-proposal cache."""
import json

import pandas as pd

from .baseline import MANIFEST_SHA256, sha256


CORRECTED_SHA256 = '5f641d2cd7a73d25d15ab4aedd30653685fbc9db7cf12a5c9489723937b3fded'
EXCLUDED_ANNOTATIONS_SHA256 = '1276bd1c1cdb0769541f9bb6c545ce006c6fca11d72fa531f3c1ba335a3bb8c3'
BOX_COLUMNS = ['x1', 'y1', 'x2', 'y2']


def load_cohorts(original_path, corrected_path):
    if sha256(original_path) != MANIFEST_SHA256 or sha256(corrected_path) != CORRECTED_SHA256:
        raise ValueError('Frozen manifest mismatch')
    manifest = pd.read_csv(original_path)
    if manifest.groupby('patient_id').split.nunique().max() != 1:
        raise ValueError('Patients cross partitions')
    train = manifest.loc[manifest.split.eq('train')].copy()
    original_dev = manifest.loc[manifest.split.eq('val')].reset_index(drop=True)
    dev = pd.read_csv(corrected_path)
    if (set(dev.split) != {'val'} or len(dev) != 405 or dev.image_uid.nunique() != 348
            or not dev.drop(columns='image_uid').equals(original_dev.drop(columns='image_uid'))
            or dev.groupby('image_uid')[['patient_id', 'W', 'H']].nunique().max().max() != 1):
        raise ValueError('Development geometry or cohort changed')
    return train, original_dev, dev


def incomplete_training_images(audit_path):
    if sha256(audit_path) != EXCLUDED_ANNOTATIONS_SHA256:
        raise ValueError('Historical excluded-annotation audit changed')
    return {row['image_uid'] for row in json.loads(audit_path.read_text()) if row['split'] == 'train'}


def local_cache(cache_path, original_dev, dev, *, minimum_confidence=.05):
    aliases = dict(zip(original_dev.image_uid, dev.image_uid))
    raw = json.loads(cache_path.read_text())
    if len(raw) != len(aliases) or {row['image_uid'] for row in raw} != set(aliases):
        raise ValueError('Existing local cache must cover the exact development cohort')
    records = {}
    for row in raw:
        uid = aliases[row['image_uid']]
        proposals = sorted((p for p in row['lesions'] if p['detection_confidence'] >= minimum_confidence),
                           key=lambda p: -p['detection_confidence'])
        if uid in records and records[uid] != proposals:
            raise ValueError('Image aliases have different predictions')
        records[uid] = proposals
    return records

