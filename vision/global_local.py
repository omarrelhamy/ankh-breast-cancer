"""Development feasibility study for a frozen global B4 feature branch and YOLO crops."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import torch

from .architecture_data import incomplete_training_images, load_cohorts, local_cache
from .baseline import sha256
from .cls_utils import eval_transform
from .common import apply_clahe
from .localized_b4 import load_b4
from .meeting_replay import match, metrics

NATIVE_DEV_SHA = '37be9ea208bae52c9eca33ec55e0b69a15a3554d4e12b54b09c4885c6096a324'
GLOBAL_SIZE = 192


def feature_vectors(model, cases, device):
    transform = eval_transform(GLOBAL_SIZE)
    batch, features = [], []
    with torch.inference_mode():
        for image in cases:
            batch.append(transform(Image.fromarray(image).convert('RGB')))
            if len(batch) == 16:
                x = torch.stack(batch).to(device)
                features.append(model.avgpool(model.features(x)).flatten(1).cpu().numpy())
                batch.clear()
        if batch:
            x = torch.stack(batch).to(device)
            features.append(model.avgpool(model.features(x)).flatten(1).cpu().numpy())
    return np.concatenate(features)


def native_dev_images(archive, dev_groups):
    fingerprints = {row['uid']: row for row in json.loads(archive.read('fingerprints.json'))['images']}
    for uid, annotations in dev_groups:
        fp = fingerprints[uid]
        raw = archive.read(f"raw/jpeg/{uid}/{fp['filename']}")
        if hashlib.sha256(raw).hexdigest() != fp['sha256']:
            raise ValueError('Native development JPEG fingerprint differs')
        gray = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
        if gray is None or gray.shape != (annotations.H.iloc[0], annotations.W.iloc[0]):
            raise ValueError('Development JPEG dimensions differ')
        enhanced = apply_clahe(gray)
        h, w = enhanced.shape
        scale = min(1., 1536 / max(h, w))
        if scale < 1.:
            enhanced = cv2.resize(enhanced, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
        # Match the training pilot archive's grayscale JPEG95 preparation.
        ok, encoded = cv2.imencode('.jpg', enhanced, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not ok:
            raise RuntimeError('Development image re-encoding failed')
        yield cv2.imdecode(encoded, cv2.IMREAD_GRAYSCALE)


def prepared_train_images(directory, train, excluded):
    paths = sorted(path for path in directory.glob('*.jpg') if path.stem not in excluded)
    owners = train.groupby('image_uid', sort=False)
    if not paths or not {p.stem for p in paths} <= set(owners.groups):
        raise ValueError('Training images are missing or include non-training UIDs')
    labels, groups, image_hashes = [], [], []
    for path in paths:
        rows = owners.get_group(path.stem)
        labels.append(int(rows.label.eq('malignant').any()))
        groups.append(rows.patient_id.iloc[0])
        image_hashes.append(sha256(path))
    if len(set(image_hashes)) != len(paths):
        raise ValueError('Prepared training sample contains duplicate JPEGs')

    def images():
        for path in paths:
            with Image.open(path) as image:
                yield np.asarray(image.convert('L'))

    return images(), np.asarray(labels), np.asarray(groups)


def fit_global(train_x, train_y, dev_x, dev_y, fit):
    model = make_pipeline(StandardScaler(), LogisticRegression(C=.001, max_iter=300))
    return model.fit(np.vstack([train_x, dev_x[fit]]), np.r_[train_y, dev_y[fit]])


def constrained_threshold(y, scores, local):
    baseline = metrics(y, local, .36)
    best_key = (-1, -1, -1., -1.)
    best = 1.01
    for threshold in np.r_[1.01, np.unique(scores)]:
        calls = scores >= threshold
        tp, fp = int(calls[y == 1].sum()), int(calls[y == 0].sum())
        if fp > baseline["fp"]:
            continue
        f1 = 2 * tp / (int(y.sum()) + tp + fp)
        key = (f1, tp, -fp, threshold)
        if key > best_key:
            best_key, best = key, float(threshold)
    return best


def rescue_threshold(y, scores):
    # Allow up to 5% of benign baseline-negative cases in each calibration fold.
    budget = int(.05 * (y == 0).sum())
    best_key, best = (-1, 0, 0.), 1.01
    for threshold in np.r_[1.01, np.unique(scores)]:
        calls = scores >= threshold
        fp = int(calls[y == 0].sum())
        key = (int(calls[y == 1].sum()), -fp, float(threshold))
        if fp <= budget and key > best_key:
            best_key, best = key, float(threshold)
    return best


def paired_f1_interval(y, baseline, candidate, patients):
    clusters = [np.flatnonzero(patients == patient) for patient in np.unique(patients)]
    rng = np.random.default_rng(42)
    differences = []
    for _ in range(1000):
        ix = np.concatenate([clusters[i] for i in rng.integers(len(clusters), size=len(clusters))])
        def f1(calls):
            return 2 * int((calls[ix] & (y[ix] == 1)).sum()) / max(1, int(calls[ix].sum() + y[ix].sum()))
        differences.append(f1(candidate) - f1(baseline))
    return np.quantile(differences, [.025, .975]).tolist()


def compare(train_x, train_y, dev_x, y, groups, local, counts, no_malignant_match):
    outer = StratifiedGroupKFold(5, shuffle=True, random_state=42)
    scores = {name: np.zeros(len(y)) for name in ('global', 'fusion', 'rescue_only')}
    calls = {name: np.zeros(len(y), dtype=bool) for name in scores}
    thresholds = {name: [] for name in scores}
    detector_empty = counts == 0
    baseline_calls = local >= .36

    def features(probability, indices):
        return np.column_stack([probability, local[indices], detector_empty[indices]])

    for outer_fit, test in outer.split(dev_x, y, groups):
        inner = StratifiedGroupKFold(3, shuffle=True, random_state=42)
        inner_oof = np.zeros(len(outer_fit))
        for fit, validation in inner.split(dev_x[outer_fit], y[outer_fit], groups[outer_fit]):
            model = fit_global(train_x, train_y, dev_x, y, outer_fit[fit])
            inner_oof[validation] = model.predict_proba(dev_x[outer_fit[validation]])[:, 1]
        fusion = LogisticRegression(C=1, max_iter=300).fit(features(inner_oof, outer_fit), y[outer_fit])
        model = fit_global(train_x, train_y, dev_x, y, outer_fit)
        gp = model.predict_proba(dev_x[test])[:, 1]
        candidates = {'global': (inner_oof, gp),
                      'fusion': (fusion.predict_proba(features(inner_oof, outer_fit))[:, 1],
                                 fusion.predict_proba(features(gp, test))[:, 1])}
        for name, (calibration, held) in candidates.items():
            threshold = constrained_threshold(y[outer_fit], calibration, local[outer_fit])
            scores[name][test], calls[name][test] = held, held >= threshold
            thresholds[name].append(threshold)
        # Exploratory follow-up: keep baseline-positive calls and add only high-scoring misses.
        negatives = ~baseline_calls[outer_fit]
        threshold = rescue_threshold(y[outer_fit][negatives], inner_oof[negatives])
        scores['rescue_only'][test] = np.where(baseline_calls[test], 1.0, gp)
        calls['rescue_only'][test] = baseline_calls[test] | (gp >= threshold)
        thresholds['rescue_only'].append(threshold)

    report = {'local': metrics(y, local, .36), 'thresholds_by_fold': thresholds}
    for name, decisions in calls.items():
        result = metrics(y, decisions, .5)
        result['auc'] = None if name == 'rescue_only' else metrics(y, scores[name], .5)['auc']
        recovered = decisions & ~baseline_calls & (y == 1)
        result.update(recovered_malignant=int(recovered.sum()),
                      paired_f1_delta_95_ci=paired_f1_interval(y, baseline_calls, decisions, groups),
                      recovered_malignant_without_matched_malignant_lesion=int((recovered & no_malignant_match).sum()),
                      recovered_malignant_without_any_proposal=int((recovered & detector_empty).sum()),
                      lost_baseline_malignant=int((~decisions & baseline_calls & (y == 1)).sum()),
                      added_benign_fp=int((decisions & ~baseline_calls & (y == 0)).sum()),
                      removed_benign_fp=int((~decisions & baseline_calls & (y == 0)).sum()))
        report[name] = result
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('manifest', 'corrected', 'cache', 'native-dev-archive', 'prepared-train',
                 'excluded-source-rows', 'b4', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    if sha256(args.native_dev_archive) != NATIVE_DEV_SHA:
        raise ValueError('Development archive differs')
    train, original_dev, dev = load_cohorts(args.manifest, args.corrected)
    cache = local_cache(args.cache, original_dev, dev)
    dev_groups = list(dev.groupby('image_uid', sort=True))
    y, patients, local, count, missing = [], [], [], [], []
    for uid, annotations in dev_groups:
        boxes = cache[uid]
        truth = annotations.label.eq('malignant').to_numpy()
        y.append(int(truth.any()))
        patients.append(annotations.patient_id.iloc[0])
        local.append(max((p['malignancy_probability'] for p in boxes), default=0.))
        count.append(len(boxes))
        missing.append(not any(truth[i] for i in match(boxes, annotations)))
    y, patients, local, count, missing = map(np.asarray, (y, patients, local, count, missing))
    if abs(metrics(y, local, .36)['f1'] - .645933014354067) > 1e-12:
        raise ValueError('Frozen 348-mammogram local baseline did not reproduce')
    train_images, train_y, train_patients = prepared_train_images(
        args.prepared_train, train, incomplete_training_images(args.excluded_source_rows))
    if set(train_patients) & set(patients) or len(np.unique(train_y)) != 2:
        raise ValueError('Training cohort is not a disjoint two-class sample')
    torch.set_num_threads(4)
    cv2.setNumThreads(1)
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    b4 = load_b4(args.b4, device)
    train_x = feature_vectors(b4, train_images, device)
    print('Frozen global training feature rows:', len(train_x), flush=True)
    with ZipFile(args.native_dev_archive) as archive:
        dev_x = feature_vectors(b4, native_dev_images(archive, dev_groups), device)
    print('Frozen global development feature rows:', len(dev_x), flush=True)
    result = compare(train_x, train_y, dev_x, y, patients, local, count, missing)
    result.update(train_images=len(train_y), train_patients=len(set(train_patients)),
                  train_malignant=int(train_y.sum()), development_patients=len(set(patients)),
                  development_images=len(y), frozen_backbone_sha256=sha256(args.b4), device=device,
                  development_only_grouped_folds=True,
                  baseline_malignant_fn_without_proposal=int(((y == 1) & (local < .36) & (count == 0)).sum()),
                  baseline_malignant_fn_without_match=int(((y == 1) & (local < .36) & missing).sum()))
    args.out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
