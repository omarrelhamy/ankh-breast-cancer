"""Validation metrics for paired imaging experiments; no threshold selection."""
import numpy as np
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix,
                             f1_score, precision_recall_curve, roc_auc_score, roc_curve)

from .tiling import iou


def classification(truth, probability, threshold):
    truth, probability = np.asarray(truth), np.asarray(probability)
    tn, fp, fn, tp = confusion_matrix(truth, probability >= threshold, labels=[0, 1]).ravel()
    both = len(set(truth)) == 2
    precision, recall, _ = precision_recall_curve(truth, probability) if both else (np.array([]), np.array([]), [])
    fpr, tpr, _ = roc_curve(truth, probability) if both else ([], [], [])
    bins = []
    ece = 0.0
    for index in range(10):
        mask = (probability >= index / 10) & ((probability < (index + 1) / 10) if index < 9 else (probability <= 1))
        if mask.any():
            observed, predicted = float(truth[mask].mean()), float(probability[mask].mean())
            ece += mask.mean() * abs(observed - predicted)
            bins.append({'n': int(mask.sum()), 'observed': observed, 'predicted': predicted})
    return dict(n=len(truth), threshold=threshold, tn=int(tn), fp=int(fp), fn=int(fn), tp=int(tp),
                f1=float(f1_score(truth, probability >= threshold, zero_division=0)),
                sensitivity=float(tp / (tp + fn)) if tp + fn else None,
                specificity=float(tn / (tn + fp)) if tn + fp else None,
                precision=float(tp / (tp + fp)) if tp + fp else 0.0,
                auc=float(roc_auc_score(truth, probability)) if both else None,
                average_precision=float(average_precision_score(truth, probability)) if both else None,
                brier=float(brier_score_loss(truth, probability)), ece=float(ece), calibration_bins=bins,
                roc={'fpr': list(fpr), 'tpr': list(tpr)},
                pr={'precision': precision.tolist(), 'recall': recall.tolist()})


def localization(lesions, annotations, match_iou=0.5):
    """Confidence-ordered one-to-one greedy matches; duplicate predictions count as unmatched."""
    matched = set()
    for lesion in sorted(lesions, key=lambda x: -x['detection_confidence']):
        overlaps = iou(np.asarray(lesion['bbox_xyxy']), annotations[['x1', 'y1', 'x2', 'y2']].to_numpy())
        eligible = [i for i in range(len(annotations)) if i not in matched and overlaps[i] >= match_iou]
        if eligible:
            matched.add(max(eligible, key=lambda i: overlaps[i]))
    return {'tp': len(matched), 'unmatched': len(lesions) - len(matched),
            'total': len(annotations),
            'by_type': {kind: {'matched': sum(annotations.iloc[i].abnormality_type == kind for i in matched),
                               'total': int(annotations.abnormality_type.eq(kind).sum())}
                        for kind in ('calc', 'mass')}}


def summarize(records, threshold=0.36, bootstrap=1000, seed=42):
    if not records:
        raise ValueError('No completed paired records')
    result = {}
    for arm in ('baseline', 'tiled'):
        rows = [r[arm] for r in records]
        metrics = classification([r['truth'] for r in records], [r['probability'] for r in rows], threshold)
        count = {key: sum(r['localization'][key] for r in rows) for key in ('tp', 'total', 'unmatched')}
        count['recall'] = count['tp'] / count['total']
        count['unmatched_per_image'] = count['unmatched'] / len(rows)
        count['by_type'] = {}
        for kind in ('calc', 'mass'):
            total = sum(r['localization']['by_type'][kind]['total'] for r in rows)
            found = sum(r['localization']['by_type'][kind]['matched'] for r in rows)
            count['by_type'][kind] = {'matched': found, 'total': total, 'recall': found / total if total else None}
        latency = np.asarray([r['seconds'] for r in rows])
        metrics.update(localization=count, mean_seconds=float(latency.mean()),
                       p95_seconds=float(np.percentile(latency, 95)),
                       no_detection_images=sum(r['proposals'] == 0 for r in rows),
                       no_detection_malignant_images=sum(r['proposals'] == 0 and image['truth'] == 1
                                                         for r, image in zip(rows, records)),
                       peak_allocated_bytes=max(r['peak_allocated_bytes'] for r in rows))
        result[arm] = metrics
    patients = sorted(set(r['patient_id'] for r in records))
    rng = np.random.default_rng(seed)
    clusters = {patient: [i for i, r in enumerate(records) if r['patient_id'] == patient] for patient in patients}
    differences = []
    for _ in range(bootstrap):
        indices = [i for patient in rng.choice(patients, len(patients), replace=True) for i in clusters[patient]]
        truth = [records[i]['truth'] for i in indices]
        scores = [f1_score(truth, [records[i][arm]['probability'] >= threshold for i in indices], zero_division=0)
                  for arm in ('baseline', 'tiled')]
        differences.append(scores[1] - scores[0])
    result['paired_patient_bootstrap'] = {'replicates': bootstrap, 'patients': len(patients),
                                         'f1_delta_95_percentile': np.percentile(differences, [2.5, 97.5]).tolist(),
                                         'selection_bias_removed': False}
    b, t = result['baseline'], result['tiled']
    calc_gain = (t['localization']['by_type']['calc']['recall'] - b['localization']['by_type']['calc']['recall']
                 if t['localization']['by_type']['calc']['total'] else None)
    gates = {'calc_recall_gain_at_least_0_05': calc_gain is not None and calc_gain >= .05,
             'pipeline_f1_gain_at_least_0_01': t['f1'] - b['f1'] >= .01,
             'no_additional_image_false_positives': t['fp'] <= b['fp'],
             'sensitivity_drop_at_most_0_02': t['sensitivity'] is not None and b['sensitivity'] is not None and
                                             t['sensitivity'] >= b['sensitivity'] - .02,
             'unmatched_per_image_increase_at_most_10_percent': t['localization']['unmatched_per_image'] <=
                                                              1.1 * b['localization']['unmatched_per_image'],
             'mean_latency_at_most_8_times': t['mean_seconds'] <= 8 * b['mean_seconds'],
             'paired_f1_interval_excludes_zero': bool(np.percentile(differences, 2.5) > 0)}
    result['acceptance_gates'] = gates
    result['decision'] = 'candidate_for_further_validation' if all(gates.values()) else 'reject_or_inconclusive'
    return result


def replay_main():
    """Replay saved development crop probabilities without loading models or identifiers."""
    import argparse
    import json
    from pathlib import Path
    import pandas as pd
    from .baseline import sha256

    parser = argparse.ArgumentParser(description=replay_main.__doc__)
    parser.add_argument('--csv', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    data = pd.read_csv(args.csv)
    if not {'truth', 'probability', 'lesion_type'}.issubset(data.columns) or data.empty:
        parser.error('Expected nonempty saved validation truth/probability/lesion_type columns')
    if (not data.truth.isin([0, 1]).all() or not np.isfinite(data.probability).all() or
        not data.probability.between(0, 1).all() or not data.lesion_type.isin(['calc', 'mass']).all()):
        parser.error('Invalid saved validation probabilities or labels')
    report = {'input_sha256': sha256(args.csv), 'threshold': .44, 'model_execution': False,
              'source_scope': 'User-supplied saved development crop predictions; not a new evaluation',
              'groups': {name: classification(group.truth, group.probability, .44)
                         for name, group in [('all', data), *list(data.groupby('lesion_type'))]}}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x', encoding='utf-8') as output:
        json.dump(report, output, indent=2, allow_nan=False)
    print('Saved validation metrics replayed without model execution')


if __name__ == '__main__':
    replay_main()
