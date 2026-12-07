"""Authorized development-only grouping correction. Never edits source manifests.

Every lesion row survives. Equal-byte UIDs are aliases only within the same patient,
validation split and coordinate system. Image truth is any malignant lesion.
"""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd
from PIL import Image

from .baseline import sha256
from .prepare_data import list_images

CORRECTED_SHA256 = '5f641d2cd7a73d25d15ab4aedd30653685fbc9db7cf12a5c9489723937b3fded'
FINGERPRINT_SHA256 = '0a9e91d916353eac86ad7f494148c1f89fba3318a567285dc4a2660f7e9e5ee3'


def reconcile(val, fingerprints):
    """Pure reconciliation; hashes must be independently verified against raw bytes before inference."""
    if not val.split.eq('val').all() or val.empty:
        raise ValueError('Only validation annotations may be reconciled')
    records = fingerprints['images']
    by_uid = {record['uid']: record for record in records}
    if len(by_uid) != len(records) or set(by_uid) != set(val.image_uid):
        raise ValueError('Fingerprint UID coverage differs from original validation')
    groups = {}
    for record in records:
        digest = record['sha256']
        if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
            raise ValueError('Invalid image fingerprint')
        groups.setdefault(digest, []).append(record['uid'])
    mapping, pairs = {}, []
    for digest, uids in sorted(groups.items()):
        rows = val.loc[val.image_uid.isin(uids)]
        if rows.patient_id.nunique() != 1 or len(rows[['W', 'H']].drop_duplicates()) != 1:
            raise ValueError('Identical-byte aliases disagree on patient or coordinate system')
        if (rows.groupby(['x1', 'y1', 'x2', 'y2']).label.nunique() > 1).any():
            raise ValueError('Exact same lesion box has conflicting labels; expert reconciliation required')
        canonical = min(uids)
        mapping.update({uid: canonical for uid in uids})
        if len(uids) > 1:
            before = [int(val.loc[val.image_uid.eq(uid), 'label'].eq('malignant').any()) for uid in sorted(uids)]
            pairs.append({'sha256': digest, 'source_uids': sorted(uids), 'canonical_uid': canonical,
                          'patient_id': str(rows.patient_id.iloc[0]), 'lesions_preserved': len(rows),
                          'before_image_truths': before, 'after_image_truth': int(rows.label.eq('malignant').any()),
                          'label_conflict_resolved_by_union': len(set(before)) > 1,
                          'dimensions_agree': True, 'same_patient': True})
    corrected = val.copy()
    corrected['image_uid'] = corrected.image_uid.map(mapping)
    # Positional equality preserves multiplicities, labels, boxes and all other fields.
    if not corrected.drop(columns='image_uid').equals(val.drop(columns='image_uid')):
        raise ValueError('Annotation content changed')
    return corrected, {'rule': 'lexicographic canonical UID per equal-byte same-patient group; retain all lesion rows; image truth is any malignant lesion',
                       'lesions': len(corrected), 'patients': corrected.patient_id.nunique(),
                       'original_uids': val.image_uid.nunique(), 'unique_images': corrected.image_uid.nunique(),
                       'duplicate_groups': pairs, 'annotation_rows_unchanged_except_image_uid': True,
                       'benign_images': int((~corrected.groupby('image_uid').label.apply(lambda x: x.eq('malignant').any())).sum()),
                       'malignant_images': int(corrected.groupby('image_uid').label.apply(lambda x: x.eq('malignant').any()).sum())}


def load_amendment(original_path, fingerprint_path, corrected_path=None):
    from .tiled_experiment import validation_manifest
    val = validation_manifest(original_path)  # Frozen original SHA and all-split patient/UID checks remain mandatory.
    if sha256(fingerprint_path) != FINGERPRINT_SHA256:
        raise ValueError('Frozen validation fingerprint record changed')
    fingerprints = json.loads(fingerprint_path.read_text())
    corrected, audit = reconcile(val, fingerprints)
    if (audit['lesions'], audit['original_uids'], audit['unique_images'], audit['patients'],
        len(audit['duplicate_groups']), sum(p['label_conflict_resolved_by_union'] for p in audit['duplicate_groups']),
        audit['benign_images'], audit['malignant_images'],
        len({p['patient_id'] for p in audit['duplicate_groups']})) != (405, 355, 348, 183, 7, 3, 188, 160, 5):
        raise ValueError('Authorized amendment count/label contract failed')
    payload = corrected.to_csv(index=False).encode('utf-8')
    if hashlib.sha256(payload).hexdigest() != CORRECTED_SHA256:
        raise ValueError('Regenerated corrected annotations differ from frozen amendment')
    if corrected_path is not None and (sha256(corrected_path) != CORRECTED_SHA256 or corrected_path.read_bytes() != payload):
        raise ValueError('Corrected manifest identity/content mismatch')
    audit.update(original_manifest_sha256=sha256(original_path), corrected_manifest_sha256=CORRECTED_SHA256,
                 fingerprints_sha256=FINGERPRINT_SHA256, current_raw_bytes_verified=False)
    return val, corrected, fingerprints, audit, payload


def verify_original_bytes(val, fingerprints, raw_root):
    """Read all 355 validation aliases, never train/test pixels; recheck saved byte identities and dimensions."""
    raw = (raw_root / 'jpeg').resolve()
    for record in fingerprints['images']:
        uid = record['uid']
        if Path(uid).name != uid or uid in {'.', '..'}:
            raise ValueError('Unsafe source UID')
        folder = (raw / uid).resolve()
        if not folder.is_relative_to(raw):
            raise ValueError('Original image path escapes root')
        paths = list_images(folder)
        if not paths or not paths[0].resolve().is_relative_to(raw):
            raise FileNotFoundError('Missing original validation alias')
        path = paths[0]
        if path.name != record['filename'] or sha256(path) != record['sha256']:
            raise ValueError('Original alias bytes/source selection changed')
        group = val.loc[val.image_uid.eq(uid)]
        with Image.open(path) as image:
            if image.size != (int(group.W.iloc[0]), int(group.H.iloc[0])):
                raise ValueError('Original alias dimensions changed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-manifest', type=Path, required=True)
    parser.add_argument('--fingerprints', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True, help='Fresh private directory')
    parser.add_argument('--raw-root', type=Path, help='Reverify current original validation bytes if available')
    args = parser.parse_args()
    val, corrected, fingerprints, audit, payload = load_amendment(args.original_manifest, args.fingerprints)
    if args.out.exists():
        parser.error('Output exists; never overwrite source or earlier amendment artifacts')
    if args.raw_root is not None:
        verify_original_bytes(val, fingerprints, args.raw_root)
        audit['current_raw_bytes_verified'] = True
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / 'validation_manifest_v2.csv').write_bytes(payload)
    pd.DataFrame({'original_row_index': val.index, 'source_image_uid': val.image_uid.to_numpy(),
                  'canonical_image_uid': corrected.image_uid.to_numpy()}).to_csv(args.out / 'annotation_lineage_v2.csv', index=False)
    (args.out / 'annotation_reconciliation_v2.json').write_text(json.dumps(audit, indent=2) + '\n')
    print(json.dumps({'lesions': audit['lesions'], 'patients': audit['patients'], 'images': audit['unique_images'],
                      'corrected_manifest_sha256': CORRECTED_SHA256,
                      'current_raw_bytes_verified': audit['current_raw_bytes_verified']}))


if __name__ == '__main__':
    main()
