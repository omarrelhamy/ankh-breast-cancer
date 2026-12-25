"""Development-only optimization within saved YOLO proposal support.

Post-NMS/top10 caches cannot recover suppressed boxes or support wider proposal
search, changed crop margins, or a different crop classifier without new features.
"""

import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold


def retain(lesions, confidence=0.05, nms=0.7, top_k=10):
    chosen = []
    for box in sorted(lesions, key=lambda x: -x['detection_confidence']):
        if box['detection_confidence'] < confidence:
            continue
        a = np.array(box['bbox_xyxy'], dtype=float)
        if not np.isfinite(a).all() or np.any(a[2:] <= a[:2]):
            raise ValueError('Invalid cached box')
        overlaps = []
        for other in chosen:
            b = np.array(other['bbox_xyxy'])
            inter = np.maximum(0, np.minimum(a[2:], b[2:]) - np.maximum(a[:2], b[:2])).prod()
            union = (a[2:] - a[:2]).prod() + (b[2:] - b[:2]).prod() - inter
            overlaps.append(inter / union)
        if not any(overlap > nms for overlap in overlaps):
            chosen.append(box)
        if len(chosen) == top_k:
            break
    return chosen


def aggregate(lesions, method='max'):
    p = sorted([x['malignancy_probability'] for x in lesions], reverse=True)
    if not p:
        return 0.0
    return max(p) if method == 'max' else float(np.mean(p[:2]))


def score(y, p):
    return dict(
        f1=float(f1_score(y, p >= 0.36, zero_division=0)),
        precision=float(precision_score(y, p >= 0.36, zero_division=0)),
        recall=float(recall_score(y, p >= 0.36, zero_division=0)),
        auc=float(roc_auc_score(y, p)),
        threshold=0.36,
    )


def canonical_records(cache, original, corrected):
    original_val = original.loc[original.split.eq('val')]
    if len(original_val) != 405 or len(corrected) != 405:
        raise ValueError('Unexpected development cohort')
    if (
        not original_val.drop(columns='image_uid')
        .reset_index(drop=True)
        .equals(corrected.drop(columns='image_uid').reset_index(drop=True))
    ):
        raise ValueError('Amendment changed annotations')
    alias = dict(zip(original_val.image_uid, corrected.image_uid))
    if {x['image_uid'] for x in cache} != set(original_val.image_uid):
        raise ValueError('Cache is not exactly the original validation cohort')
    records = {}
    for row in cache:
        uid = alias[row['image_uid']]
        if uid in records and records[uid]['lesions'] != row['lesions']:
            raise ValueError('Duplicate image aliases have different predictions')
        records[uid] = dict(image_uid=uid, lesions=row['lesions'])
    for uid, row in records.items():
        annotations = corrected.loc[corrected.image_uid.eq(uid)]
        row.update(truth=int(annotations.label.eq('malignant').any()), patient_id=str(annotations.patient_id.iloc[0]))
    if len(records) != 348:
        raise ValueError('Canonical development count mismatch')
    return [records[uid] for uid in sorted(records)]


def optimize(records):
    configs = list(itertools.product((0.01, 0.05, 0.10, 0.20), (0.3, 0.5, 0.7), (3, 5, 10), ('max', 'top2_mean')))
    y = np.array([r['truth'] for r in records])
    groups = np.array([r['patient_id'] for r in records])
    predictions = np.array([[aggregate(retain(r['lesions'], c, n, k), a) for r in records] for c, n, k, a in configs])
    baseline = np.array([aggregate(retain(r['lesions'])) for r in records])
    if abs(score(y, baseline)['f1'] - 0.645933014354067) > 1e-10:
        raise ValueError('Corrected baseline replay failed')
    best = max(range(len(configs)), key=lambda i: score(y, predictions[i])['f1'])
    oof = np.zeros(len(y))
    fold_selections = []
    for fit, check in StratifiedGroupKFold(5, shuffle=True, random_state=42).split(y, y, groups):
        selected = max(range(len(configs)), key=lambda i: score(y[fit], predictions[i, fit])['f1'])
        oof[check] = predictions[selected, check]
        fold_selections.append(dict(config=configs[selected], patient_overlap=0))
    return dict(
        baseline=score(y, baseline),
        exploratory_best=score(y, predictions[best]),
        selected_config=configs[best],
        selection_oof=score(y, oof),
        folds=fold_selections,
        grid=[dict(config=c, **score(y, p)) for c, p in zip(configs, predictions)],
        n=len(records),
        patients=len(set(groups)),
        inference_calls=0,
        holdout_access=False,
        target_080_met=score(y, oof)['f1'] >= 0.80,
        limitations=[
            'Only already post-NMS/top10 cached proposals available.',
            'NMS is additional suppression only; original suppression cannot be undone.',
            'Margins and KNN rescoring require predicted-crop pixels or embeddings.',
            'OOF selection uses a historically reused development cohort; not independent validation.',
        ],
    )


def audit_localization(records, annotations):
    from .experiment_metrics import localization

    result = {}
    for name, config in [('original_cached_operating_point', None), ('exploratory_top5', (0.05, 0.7, 5))]:
        counts = []
        for row in records:
            # Original cache already underwent detector NMS: do not apply it twice.
            proposals = (
                [p for p in row['lesions'] if p['detection_confidence'] >= 0.05]
                if config is None
                else retain(row['lesions'], *config)
            )
            counts.append(localization(proposals, annotations.loc[annotations.image_uid.eq(row['image_uid'])]))
        tp = sum(c['tp'] for c in counts)
        fp = sum(c['unmatched'] for c in counts)
        total = sum(c['total'] for c in counts)
        result[name] = dict(
            tp=tp,
            fp=fp,
            fn=total - tp,
            f1=2 * tp / (tp + fp + total),
            precision=tp / (tp + fp),
            recall=tp / total,
            by_type={
                kind: dict(
                    matched=sum(c['by_type'][kind]['matched'] for c in counts),
                    total=sum(c['by_type'][kind]['total'] for c in counts),
                )
                for kind in ['mass', 'calc']
            },
        )
    result['coordinate_audit'] = dict(
        lesions=len(annotations),
        bounds_valid=bool(
            (
                (annotations.x1 >= 0)
                & (annotations.y1 >= 0)
                & (annotations.x2 <= annotations.W)
                & (annotations.y2 <= annotations.H)
                & (annotations.x2 > annotations.x1)
                & (annotations.y2 > annotations.y1)
            ).all()
        ),
        pixel_mask_alignment_reaudited=False,
    )
    return result


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser()
    for name in ('cache', 'manifest', 'corrected', 'out'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    original = pd.read_csv(args.manifest)
    corrected = pd.read_csv(args.corrected)
    records = canonical_records(json.loads(args.cache.read_text()), original, corrected)
    result = optimize(records)
    result['detector_localization'] = audit_localization(records, corrected)
    result['cache_sha256'] = hashlib.sha256(args.cache.read_bytes()).hexdigest()
    args.out.write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != 'grid'}, indent=2))
