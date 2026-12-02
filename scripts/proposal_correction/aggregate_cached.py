"""Evaluate proposal aggregation with frozen B4 features and December 2 heads."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, softmax
from sklearn.metrics import confusion_matrix, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import normalize


def overlap(box, other):
    intersection = np.maximum(0, np.minimum(box[2:], other[2:]) -
                              np.maximum(box[:2], other[:2])).prod()
    union = (box[2:] - box[:2]).prod() + (other[2:] - other[:2]).prod() - intersection
    return intersection / union


def aggregate(boxes, confidence, lesion, malignancy):
    """Rank by detector and lesion evidence, then pool at most two distinct regions."""
    if not len(boxes):
        return 0.0
    reliability = np.sqrt(confidence) * lesion
    ranking = np.argsort(-reliability, kind="stable")
    first = ranking[0]
    if reliability[first] <= 0:
        return 0.0
    primary = float(malignancy[first])
    for second in ranking[1:]:
        if overlap(boxes[first], boxes[second]) < 0.25:
            support = float(malignancy[second] * reliability[second] / reliability[first])
            return primary + 0.25 * (1 - primary) * support
    return primary


def load_shards(root, split, n_images):
    blocks = []
    features = []
    for start in range(0, n_images, 24):
        with np.load(root / f"{split}_{start:03}.npz", allow_pickle=False) as shard:
            rows = json.loads(shard["rows"].item())
            values = shard["features"]
            if values.shape != (len(rows), 1792) or not np.isfinite(values).all():
                raise ValueError(f"Invalid {split} feature shard at index {start}")
            blocks.extend(rows)
            features.append(values)
    return pd.DataFrame(blocks), normalize(np.concatenate(features))


def proposal_scores(root, features, binary):
    name = "presence" if binary else "pathology"
    with np.load(root / f"head_{name}.npz", allow_pickle=False) as head:
        logits = features @ head["coef"].T + head["intercept"]
        classes = head["classes"].tolist()
    if binary:
        if classes != ["False", "True"]:
            raise ValueError("Unexpected presence class order")
        return expit(logits.ravel())
    return softmax(logits, axis=1)[:, classes.index("malignant")]


def metrics(truth, calls, scores):
    tn, fp, fn, tp = (int(n) for n in confusion_matrix(truth, calls, labels=[False, True]).ravel())
    return dict(tn=tn, fp=fp, fn=fn, tp=tp, f1=2*tp/(2*tp+fp+fn),
                precision=tp/(tp+fp) if tp+fp else 0.0, recall=tp/(tp+fn),
                specificity=tn/(tn+fp), accuracy=(tp+tn)/len(truth),
                auc=roc_auc_score(truth, scores) if scores is not None else None)


def bootstrap(cases, calls, baseline):
    groups = list(cases.groupby("patient", sort=True).indices.values())
    positive = cases.truth.to_numpy()
    contributions = np.array([
        [positive[g].sum(), calls[g].sum(), baseline[g].sum(),
         (positive[g] & calls[g]).sum(), (positive[g] & baseline[g]).sum()]
        for g in groups
    ])
    rng = np.random.default_rng(21)
    draws = rng.integers(0, len(groups), size=(2000, len(groups)))
    positives, predicted, original, tp, base_tp = contributions[draws].sum(axis=1).T
    delta = 2 * tp / (positives + predicted) - 2 * base_tp / (positives + original)
    return np.quantile(delta, [0.025, 0.975]).tolist()


def evaluate(root):
    train, _ = load_shards(root, "train", 192)
    rows, x = load_shards(root, "dev", 348)
    dev = pd.read_csv(root / "dev.csv")
    manifest = pd.read_csv(root / "manifest.csv", usecols=["split", "patient_id", "image_uid"])
    training = manifest.loc[manifest.split.eq("train"), ["image_uid", "patient_id"]].drop_duplicates()
    if (set(dev.split) != {"val"} or len(dev) != 405 or
            not set(training.patient_id).isdisjoint(dev.patient_id)):
        raise ValueError("Unexpected cohort or train/development patient overlap")
    train_identity = set(zip(training.image_uid, training.patient_id))
    dev_identity = set(zip(dev.image_uid, dev.patient_id))
    if (not set(zip(train.uid, train.patient)).issubset(train_identity) or
            not set(zip(rows.uid, rows.patient)).issubset(dev_identity) or
            train.label.value_counts().to_dict() != {"background": 287, "benign": 100, "malignant": 96}):
        raise ValueError("Cached proposals do not match their manifests")
    if dev.groupby("image_uid").patient_id.nunique().max() != 1:
        raise ValueError("Ambiguous patient identity")
    cases = (dev.assign(truth=dev.label.eq("malignant")).groupby("image_uid")
             .agg(patient=("patient_id", "first"), truth=("truth", "max")))
    if (len(cases), cases.patient.nunique()) != (348, 183):
        raise ValueError("Incomplete development cohort")

    rows["lesion"] = proposal_scores(root, x, binary=True)
    rows["presence"] = rows.lesion * rows.malignancy_probability
    rows["pathology"] = proposal_scores(root, x, binary=False)
    maxima = rows.groupby("uid")[["malignancy_probability", "presence", "pathology"]].max()
    pooled = {}
    for uid, candidates in rows.groupby("uid"):
        pooled[uid] = aggregate(np.array(candidates.bbox_xyxy.tolist()),
                                candidates.detection_confidence.to_numpy(),
                                candidates.lesion.to_numpy(), candidates.presence.to_numpy())
    cases = cases.join(maxima).join(pd.Series(pooled, name="bounded_aggregation")).fillna(0)
    baseline = cases.malignancy_probability.ge(0.36).to_numpy()
    results = {"baseline": metrics(cases.truth, baseline, cases.malignancy_probability)}
    if [results["baseline"][key] for key in ("tn", "fp", "fn", "tp")] != [65, 123, 25, 135]:
        raise ValueError("Original operating point did not reproduce")
    folds = list(StratifiedGroupKFold(5, shuffle=True, random_state=21).split(
        cases, cases.truth, cases.patient))
    for name in ("presence", "pathology", "bounded_aggregation"):
        calls = np.zeros(len(cases), dtype=bool)
        for fit_idx, validation in folds:
            calibration = cases.iloc[fit_idx]
            needed = (calibration.truth & baseline[fit_idx]).sum()
            cutoff = calibration.loc[calibration.truth, name].nlargest(needed).min()
            calls[validation] = cases.iloc[validation][name].ge(cutoff)
        result = metrics(cases.truth, calls, cases[name])
        result["delta_f1"] = result["f1"] - results["baseline"]["f1"]
        result["delta_f1_patient_bootstrap_95"] = bootstrap(cases, calls, baseline)
        results[name] = result
    return {"evaluation": "exploratory patient-grouped development calibration",
            "mammograms": len(cases), "patients": int(cases.patient.nunique()), "metrics": results}


def replay_rescue(root):
    """Replay the archived veto and a single rescored low-confidence candidate."""
    cases = pd.read_csv(root / "case_results.csv").set_index("image_uid", verify_integrity=True)
    proposals = pd.read_csv(root / "low_candidates.csv").set_index("uid", verify_integrity=True)
    if len(cases) != 348 or set(proposals.index) != set(cases.index):
        raise ValueError("Unexpected archived candidate coverage")
    if set(cases.fold) != set(range(5)) or cases.groupby("patient").fold.nunique().max() != 1:
        raise ValueError("Invalid archived calibration folds")
    rescue_score = (proposals.score * proposals.quality).reindex(cases.index)
    veto = np.zeros(len(cases), dtype=bool)
    rescue = np.zeros(len(cases), dtype=bool)
    for fold in sorted(cases.fold.unique()):
        validation = cases.fold.eq(fold)
        positive = ~validation & cases.truth & cases.baseline
        negative = ~validation & ~cases.truth & ~cases.baseline
        veto[validation] = cases.loc[validation, "presence"].ge(cases.loc[positive, "presence"].min())
        rescue[validation] = rescue_score[validation].gt(rescue_score[negative].max())
    baseline = cases.baseline.to_numpy()
    variants = {"baseline": baseline, "rescue_only": baseline | rescue,
                "veto_only": baseline & veto, "combined": (baseline & veto) | rescue}
    archived = pd.read_csv(root / "paired_results.csv").set_index("image_uid", verify_integrity=True)
    archived = archived.loc[cases.index]
    for name, column in (("rescue_only", "call"), ("veto_only", "veto_call"), ("combined", "combined")):
        if not np.array_equal(variants[name], archived[column].astype(bool)):
            raise ValueError(f"Archived {name} decisions did not reproduce")
    results = {}
    for name, calls in variants.items():
        scores = cases.malignancy_probability if name == "baseline" else None
        result = metrics(cases.truth, calls, scores)
        result["delta_f1"] = result["f1"] - metrics(cases.truth, baseline, None)["f1"]
        result["delta_f1_patient_bootstrap_95"] = bootstrap(cases, calls, baseline)
        results[name] = result
    return {"evaluation": "exploratory patient-grouped replay of archived post-NMS candidates",
            "candidates_per_mammogram": 1, "metrics": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--replay-rescue", action="store_true")
    args = parser.parse_args()
    run = replay_rescue if args.replay_rescue else evaluate
    payload = json.dumps(run(args.cache), indent=2) + "\n"
    temporary = args.output.with_suffix(".tmp")
    temporary.write_text(payload)
    temporary.replace(args.output)
    print(payload, end="")
