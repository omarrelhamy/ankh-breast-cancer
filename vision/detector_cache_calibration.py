"""Evaluate extra confidence filtering and suppression on archived YOLO proposals."""
import argparse
from dataclasses import asdict, dataclass
from itertools import product
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold

from .architecture_data import BOX_COLUMNS, load_cohorts, local_cache
from .baseline import sha256
from .recall_constrained_calibration import summarize


CACHE_SHA256 = '9af626d9422dc7019a5714586675738f436dc28157a601352b294660447e7514'
BASELINE_CONFIDENCE = .05
CASE_THRESHOLD = .36
CONFIDENCES = (.01, .02, .03, .04, .05, .06, .075, .10, .15, .20, .30)
SUPPRESSION = (1., .60, .50, .40, .30, .20)


@dataclass(frozen=True)
class Settings:
    confidence: float
    suppression_iou: float


BASELINE = Settings(BASELINE_CONFIDENCE, 1.)


def overlaps(left, right):
    intersection = np.maximum(0, np.minimum(left[:, None, 2:], right[:, 2:])
                              - np.maximum(left[:, None, :2], right[:, :2])).prod(axis=2)
    area_left = (left[:, 2:] - left[:, :2]).prod(axis=1)
    area_right = (right[:, 2:] - right[:, :2]).prod(axis=1)
    union = area_left[:, None] + area_right - intersection
    return np.divide(intersection, union, out=np.zeros_like(intersection), where=union > 0)


def image_scores(rows, proposals, configurations):
    boxes = np.array([p['bbox_xyxy'] for p in proposals], dtype=float).reshape(-1, 4)
    confidence = np.array([p['detection_confidence'] for p in proposals])
    malignancy = np.array([p['malignancy_probability'] for p in proposals])
    calcification = rows.abnormality_type.eq('calc').to_numpy()
    reference_iou = overlaps(boxes, rows[BOX_COLUMNS].to_numpy(dtype=float))
    duplicate_iou = overlaps(boxes, boxes)
    outcomes = []
    for policy in configurations:
        kept = []
        available = np.ones(len(rows), dtype=bool)
        for i in np.flatnonzero(confidence >= policy.confidence):
            if np.any(duplicate_iou[i, kept] > policy.suppression_iou):
                continue
            kept.append(i)
            candidates = np.flatnonzero(available & (reference_iou[i] >= .50))
            if candidates.size:
                available[candidates[np.argmax(reference_iou[i, candidates])]] = False
        hits = ~available
        outcomes.append((int(sum(hits & calcification)), int(sum(hits & ~calcification)),
                         len(kept) - int(sum(hits)), float(malignancy[kept].max(initial=0.))))
    return outcomes


def evaluate(outcomes, truth, lesion_count):
    calc_tp, mass_tp, fp = outcomes[:, :3].sum(axis=0).astype(int).tolist()
    calc_total, mass_total = lesion_count.sum(axis=0).tolist()
    tp = calc_tp + mass_tp
    fn = calc_total + mass_total - tp
    scores = outcomes[:, 3]
    calls = scores >= CASE_THRESHOLD
    case_tp, case_fp, case_fn, case_tn = map(int, (
        sum(calls & truth), sum(calls & ~truth), sum(~calls & truth), sum(~calls & ~truth)))
    return {
        'detector': {'f1': 2 * tp / (2 * tp + fp + fn), 'tp': tp, 'fp': fp, 'fn': fn,
                     'precision': tp / max(1, tp + fp), 'recall': tp / (tp + fn),
                     'fp_per_image': fp / len(truth),
                     'calcification': {'tp': calc_tp, 'total': calc_total},
                     'mass': {'tp': mass_tp, 'total': mass_total}},
        'pipeline': {'f1': 2 * case_tp / (2 * case_tp + case_fp + case_fn),
                     'tp': case_tp, 'fp': case_fp, 'fn': case_fn, 'tn': case_tn,
                     'precision': case_tp / max(1, case_tp + case_fp),
                     'recall': case_tp / (case_tp + case_fn), 'auc': float(roc_auc_score(truth, scores))},
    }


def select(grid, fit, options, truth, lesion_count):
    baseline = grid[fit, 0]
    totals = baseline[:, :2].sum(axis=0)
    baseline_positive = truth[fit] & (baseline[:, 3] >= CASE_THRESHOLD)
    lesion_total = lesion_count[fit].sum()

    def objective(index):
        result = grid[fit, index]
        calc_tp, mass_tp, fp = result[:, :3].sum(axis=0)
        if (calc_tp < totals[0] or mass_tp < totals[1]
                or np.any(result[baseline_positive, 3] < CASE_THRESHOLD)):
            return -1.
        tp = calc_tp + mass_tp
        return 2 * tp / (tp + fp + lesion_total)

    # The baseline is first and wins ties.
    return max(options, key=objective)


def low_confidence_rescue(grid, configurations, truth, folds):
    baseline_scores = grid[:, 0, 3]
    baseline_calls = baseline_scores >= CASE_THRESHOLD
    # For baseline-negative cases, any newly qualifying score comes from a .01–.05 proposal.
    rescue_scores = grid[:, configurations.index(Settings(.01, 1.)), 3]
    combined_scores = baseline_scores.copy()
    calls = baseline_calls.copy()
    thresholds = []
    for fit, check in folds:
        benign = fit[~baseline_calls[fit] & ~truth[fit]]
        malignant = fit[~baseline_calls[fit] & truth[fit]]
        benign_ceiling = float(rescue_scores[benign].max(initial=0.))
        usable = rescue_scores[malignant][(rescue_scores[malignant] > benign_ceiling)
                                          & (rescue_scores[malignant] >= CASE_THRESHOLD)]
        threshold = None if not usable.size else float(usable.min())
        if threshold is not None:
            added = check[~baseline_calls[check] & (rescue_scores[check] >= threshold)]
            calls[added] = True
            combined_scores[added] = rescue_scores[added]
        thresholds.append(threshold)
    added = calls & ~baseline_calls
    return {'fold_rescue_thresholds': thresholds, 'out_of_fold': summarize(truth, calls, combined_scores),
            'malignant_rescued': int(sum(added & truth)),
            'benign_fp_added': int(sum(added & ~truth))}


def run(manifest, corrected, cache_path):
    if sha256(cache_path) != CACHE_SHA256:
        raise ValueError('Archived development predictions changed')
    _, original_dev, dev = load_cohorts(manifest, corrected)
    cache = local_cache(cache_path, original_dev, dev, minimum_confidence=.01)
    configurations = [BASELINE] + [Settings(*pair) for pair in product(CONFIDENCES, SUPPRESSION)
                                  if Settings(*pair) != BASELINE]
    data = list(dev.groupby('image_uid', sort=True))
    truth = np.array([rows.label.eq('malignant').any() for _, rows in data])
    patients = np.array([rows.patient_id.iloc[0] for _, rows in data])
    lesion_count = np.array([(rows.abnormality_type.eq('calc').sum(), rows.abnormality_type.eq('mass').sum())
                             for _, rows in data])
    grid = np.array([image_scores(rows, cache[uid], configurations) for uid, rows in data])
    baseline = evaluate(grid[:, 0], truth, lesion_count)
    if (baseline['detector']['tp'], baseline['detector']['fp'], baseline['pipeline']['tp'],
            baseline['pipeline']['fp']) != (165, 1048, 135, 123):
        raise ValueError('Frozen baseline predictions failed to reproduce')

    folds = list(StratifiedGroupKFold(5, shuffle=True, random_state=42).split(grid, truth, patients))
    arms = {'confidence': [i for i, c in enumerate(configurations) if c.suppression_iou == 1.],
            'suppression': [i for i, c in enumerate(configurations) if c.confidence == BASELINE_CONFIDENCE],
            'combined': list(range(len(configurations)))}
    report = {'mammograms': len(data), 'lesions': int(lesion_count.sum()), 'patients': len(set(patients)),
              'cache_sha256': CACHE_SHA256, 'baseline': baseline, 'arms': {}}
    report['fixed_diagnostics'] = [dict(settings=asdict(policy), **evaluate(
        grid[:, configurations.index(policy)], truth, lesion_count)) for policy in
        (Settings(.01, 1.), Settings(.10, 1.), Settings(.20, 1.), Settings(.05, .20))]
    report['low_confidence_rescue'] = low_confidence_rescue(grid, configurations, truth, folds)
    for name, options in arms.items():
        held = np.empty_like(grid[:, 0])
        selected = []
        for fit, check in folds:
            index = select(grid, fit, options, truth, lesion_count)
            held[check] = grid[check, index]
            selected.append(asdict(configurations[index]))
        metrics = evaluate(held, truth, lesion_count)
        original_positive = grid[:, 0, 3] >= CASE_THRESHOLD
        current_positive = held[:, 3] >= CASE_THRESHOLD
        metrics['malignant_calls_lost'] = int(sum(truth & original_positive & ~current_positive))
        metrics['malignant_calls_gained'] = int(sum(truth & ~original_positive & current_positive))
        report['arms'][name] = {'out_of_fold': metrics, 'fold_settings': selected}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('manifest', 'corrected', 'cache', 'out'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    args = parser.parse_args()
    args.out.write_text(json.dumps(run(args.manifest, args.corrected, args.cache), indent=2) + '\n')


if __name__ == '__main__':
    main()
