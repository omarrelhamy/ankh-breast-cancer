"""Calibrate saved crop and mammogram predictions with patient-isolated folds."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold

from .architecture_data import load_cohorts, local_cache
from .baseline import sha256


WEIGHTS = (0., .25, .5, .75, 1.)
CROP_PREDICTIONS_SHA256 = 'd9c4e0ee85b14af6cc3e1257514400c1a3ab702c83828fd4589a008cafdda2ce'


def summarize(truth, calls, probability):
    tn, fp, fn, tp = map(int, confusion_matrix(truth, calls, labels=[0, 1]).ravel())
    return {
        'tn': tn, 'fp': fp, 'fn': fn, 'tp': tp,
        'f1': 2 * tp / max(1, 2 * tp + fp + fn),
        'precision': tp / max(1, tp + fp), 'recall': tp / max(1, tp + fn),
        'auc': float(roc_auc_score(truth, probability)),
        'average_precision': float(average_precision_score(truth, probability)),
    }


def select(truth, reference, scores, recall_groups):
    """Optimize F1 subject to calibration-fold TP floors and a benign FP ceiling."""
    true_positives = truth & reference
    fp_limit = int((~truth & reference).sum())
    best_key = (2 * int(true_positives.sum()) / (int(truth.sum()) + int(reference.sum())),
                int(true_positives.sum()), -fp_limit)
    best = None
    tp_limits = np.count_nonzero(recall_groups & true_positives, axis=1)
    for name, probability in scores.items():
        thresholds = np.unique(probability)[::-1]
        decisions = probability >= thresholds[:, None]
        tp = (decisions & truth).sum(axis=1)
        fp = (decisions & ~truth).sum(axis=1)
        group_tp = decisions.astype(int) @ (recall_groups & truth).T
        feasible = (fp <= fp_limit) & np.all(group_tp >= tp_limits, axis=1)
        for index in np.flatnonzero(feasible):
            key = (2 * tp[index] / (truth.sum() + tp[index] + fp[index]),
                   int(tp[index]), -int(fp[index]))
            if key > best_key:
                best_key = key
                best = (name, float(thresholds[index]))
    return best


def grouped_predictions(truth, patients, baseline, threshold, candidates, strata):
    calls = baseline >= threshold
    held_scores, held_calls = baseline.copy(), calls.copy()
    assignments = np.full(len(truth), -1)
    settings = []
    folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    for fold, (fit, test) in enumerate(folds.split(baseline, truth, patients), 1):
        chosen = select(truth[fit], calls[fit], {name: score[fit] for name, score in candidates.items()},
                        strata[:, fit])
        if chosen is not None:
            name, cutoff = chosen
            held_scores[test] = candidates[name][test]
            held_calls[test] = held_scores[test] >= cutoff
        settings.append({'fold': fold, 'calibration_patients': int(np.unique(patients[fit]).size),
                         'evaluation_patients': int(np.unique(patients[test]).size),
                         'score': chosen[0] if chosen else 'locked_baseline',
                         'threshold': chosen[1] if chosen else threshold})
        assignments[test] = fold
    if (assignments < 0).any():
        raise ValueError('Incomplete patient-grouped calibration')
    return held_scores, held_calls, assignments, settings


def compare(truth, patients, baseline, threshold, candidates, subtypes=None):
    subtypes = subtypes or {}
    strata = np.stack([np.ones(len(truth), dtype=bool), *subtypes.values()])
    scores, calls, folds, settings = grouped_predictions(
        truth, patients, baseline, threshold, candidates, strata)
    original = baseline >= threshold
    original_metrics = summarize(truth, original, baseline)
    candidate_metrics = summarize(truth, calls, scores)
    # A calibration-fold constraint does not imply the same constraint on held-out patients.
    changes = {'malignant_recovered': int((truth & calls & ~original).sum()),
               'malignant_lost': int((truth & ~calls & original).sum()),
               'benign_fp_removed': int((~truth & ~calls & original).sum()),
               'benign_fp_added': int((~truth & calls & ~original).sum())}
    subgroups = {name: {'baseline': summarize(truth[ix], original[ix], baseline[ix]),
                        'calibrated': summarize(truth[ix], calls[ix], scores[ix])}
                 for name, ix in subtypes.items()}
    passed = (candidate_metrics['f1'] > original_metrics['f1']
              and candidate_metrics['tp'] >= original_metrics['tp']
              and candidate_metrics['fp'] <= original_metrics['fp']
              and all(m['calibrated']['tp'] >= m['baseline']['tp'] for m in subgroups.values()))
    report = {'baseline': original_metrics, 'calibrated': candidate_metrics, 'settings': settings,
              'subgroups': subgroups, 'changes': changes, 'passes_recall_and_f1_gate': passed}
    return report, (scores, calls, folds)


def read_crop_predictions(path, dev):
    if sha256(path) != CROP_PREDICTIONS_SHA256:
        raise ValueError('The archived paired crop predictions changed')
    frame = pd.read_csv(path)
    expected = dev.assign(truth=dev.label.eq('malignant')).rename(columns={'abnormality_type': 'lesion_type'})
    fields = ['patient_id', 'lesion_type', 'truth']
    if (len(frame) != 405 or frame.crop.nunique() != 405 or
            not frame.groupby(fields).size().equals(expected.groupby(fields).size())):
        raise ValueError('Crop prediction cohort differs from the corrected manifest')
    if not np.allclose(frame.candidate, (frame.b4 + frame.reference) / 2, atol=1e-7, rtol=0):
        raise ValueError('Archived equal-weight ensemble does not reproduce')
    return frame


def crop_comparison(frame):
    y = frame.truth.to_numpy(dtype=bool)
    b4, resnet = frame.b4.to_numpy(), frame.reference.to_numpy()
    blend = {f'b4_weight_{weight:g}': weight * b4 + (1 - weight) * resnet for weight in WEIGHTS}
    subtypes = {name: frame.lesion_type.eq(name).to_numpy() for name in ('calc', 'mass')}
    report, _ = compare(y, frame.patient_id.to_numpy(), b4, .44, blend, subtypes)
    equal = frame.candidate.to_numpy()
    report.update(fixed_equal_blend=summarize(y, equal >= .48, equal),
                  resnet=summarize(y, resnet >= .48, resnet))
    report['passes_fixed_ensemble_f1'] = report['calibrated']['f1'] > report['fixed_equal_blend']['f1']
    return report


def case_scores(b4_boxes, resnet_boxes):
    def proposal_keys(boxes):
        return [(item['bbox_xyxy'], item['detection_confidence']) for item in boxes]

    if proposal_keys(b4_boxes) != proposal_keys(resnet_boxes):
        raise ValueError('Classifier probabilities refer to different detector proposals')
    b4 = np.array([item['malignancy_probability'] for item in b4_boxes])
    resnet = np.array([item['malignancy_probability'] for item in resnet_boxes])
    result = {f'proposal_b4_weight_{weight:g}': float((weight * b4 + (1 - weight) * resnet).max(initial=0))
              for weight in WEIGHTS}
    # A continuous consensus score requires corroboration on the same crop.
    result['proposal_geometric_mean'] = float(np.sqrt(b4 * resnet).max(initial=0))
    return result


def additive_rescue(truth, patients, baseline, rescue_score):
    """Keep every original positive and calibrate rescues on original negatives."""
    original = baseline >= .36
    candidate = original.copy()
    folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    settings = []
    for fold, (fit, test) in enumerate(folds.split(baseline, truth, patients), 1):
        eligible = fit[~original[fit]]
        benign_ceiling = np.max(rescue_score[eligible[~truth[eligible]]], initial=0.)
        qualifying = eligible[truth[eligible] & (rescue_score[eligible] > benign_ceiling)]
        threshold = float(rescue_score[qualifying].min()) if len(qualifying) else None
        if threshold is not None:
            candidate[test] |= rescue_score[test] >= threshold
        settings.append({'fold': fold, 'rescue_threshold': threshold,
                         'calibration_malignant_rescues': len(qualifying)})
    result = summarize(truth, candidate, rescue_score)
    # Fold-specific cutoffs are a decision rule and do not define one calibrated ranking.
    result.pop('auc')
    result.pop('average_precision')
    baseline_fp = int((original & ~truth).sum())
    result.update(settings=settings, malignant_recovered=int((candidate & ~original & truth).sum()),
                  benign_fp_added=result['fp'] - baseline_fp,
                  passes_recall_and_fp_gate=bool(result['fp'] == baseline_fp and (candidate != original).any()))
    return result


def pipeline_comparison(dev, b4_cache, resnet_cache):
    groups = list(dev.groupby('image_uid', sort=True))
    y = np.array([anns.label.eq('malignant').any() for _, anns in groups])
    patients = np.array([anns.patient_id.iloc[0] for _, anns in groups])
    variants = pd.DataFrame([case_scores(b4_cache[uid], resnet_cache[uid]) for uid, _ in groups])
    b4 = variants['proposal_b4_weight_1'].to_numpy()
    report, (scores, calls, folds) = compare(y, patients, b4, .36,
                                             {col: variants[col].to_numpy() for col in variants})
    report['additive_rescue'] = additive_rescue(y, patients, b4, variants['proposal_b4_weight_0'].to_numpy())
    # Keep de-identified numerical examples separate from UID-bearing source records.
    original = b4 >= .36
    examples = {}
    for label, eligible in {'malignant_recovered': y & ~original & calls,
                            'malignant_lost': y & original & ~calls,
                            'benign_fp_removed': ~y & original & ~calls,
                            'benign_fp_added': ~y & ~original & calls}.items():
        examples[label] = [{'fold': int(folds[i]), 'original_score': float(b4[i]),
                            'candidate_score': float(scores[i]), 'original_call': bool(original[i]),
                            'candidate_call': bool(calls[i]),
                            'retained_proposals': len(b4_cache[groups[i][0]])}
                           for i in np.flatnonzero(eligible)[:2]]
    report['mammogram_examples'] = examples
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('manifest', 'corrected', 'paired-crops', 'b4-cache', 'resnet-cache', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    _, original, dev = load_cohorts(args.manifest, args.corrected)
    crops = crop_comparison(read_crop_predictions(args.paired_crops, dev))
    b4, resnet = (local_cache(path, original, dev) for path in (args.b4_cache, args.resnet_cache))
    pipeline = pipeline_comparison(dev, b4, resnet)
    if (abs(crops['baseline']['f1'] - .726790450928382) > 1e-12
            or abs(pipeline['baseline']['f1'] - .645933014354067) > 1e-12):
        raise ValueError('Frozen development baseline failed replay')
    hashed = {name: sha256(getattr(args, name)) for name in
              ('manifest', 'corrected', 'paired_crops', 'b4_cache', 'resnet_cache')}
    report = {'protocol': 'patient-grouped five-fold calibration, seed 42', 'input_sha256': hashed,
              'development_patients': int(dev.patient_id.nunique()), 'crops': crops, 'pipeline': pipeline}
    with args.out.open('x') as output:
        json.dump(report, output, indent=2)
        output.write('\n')


if __name__ == '__main__':
    main()
