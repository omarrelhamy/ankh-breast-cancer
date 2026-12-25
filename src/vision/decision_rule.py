"""Phase 4: choose and freeze the mammogram-level decision rule on validation.

Reads boxes.csv and truth.csv written by vision.detector_eval (validation only) and
scores each candidate rule per mammogram:

  max_prob        current rule: highest malignant probability among kept boxes
  conf_x_prob     highest (detector confidence x malignant probability)
  skip_normal     like max_prob, ignoring boxes the classifier calls normal
                  (three-class classifiers only)
  topK_confC      max_prob over the top K boxes with confidence >= C (K in 3, 5; C in 0.25, 0.40)

For each rule the threshold is the one with the best F1 among thresholds keeping
recall >= --min-recall. The winner is the rule with the best F1 at that threshold;
rule, threshold and scores are written to frozen_rule.json, with a patient-free
bootstrap 95% interval (mammograms resampled) for the winner's F1 and AUC at the frozen
threshold. Both rule and threshold are chosen on validation, so that F1 is optimistic:
the number to report is the single test run in Phase 5. Never run on test data.

Only boxes the Phase 2 rule keeps are used (confidence >= --conf, rank <= --max-boxes),
because detector_eval scores more boxes than that for merged systems. If the eval
folder has no truth.csv, pass --manifest and --raw-root to rebuild it with the same
validation cohort (identical images merged, 348 mammograms).
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, roc_auc_score


def rule_scores(boxes, mammograms, conf=0.10, max_boxes=10):
    kept = boxes[boxes.malignant_probability.notna() & (boxes.confidence >= conf)
                 & (boxes["rank"] <= max_boxes)].copy()
    kept["cxp"] = kept.confidence * kept.malignant_probability
    rules = {
        "max_prob": kept.groupby("mammogram").malignant_probability.max(),
        "conf_x_prob": kept.groupby("mammogram").cxp.max(),
    }
    if kept.normal_probability.notna().any():
        benign = 1 - kept.malignant_probability - kept.normal_probability
        is_normal = (kept.normal_probability > kept.malignant_probability) & (kept.normal_probability > benign)
        rules["skip_normal"] = kept[~is_normal].groupby("mammogram").malignant_probability.max()
    for k in (3, 5):
        for c in (0.25, 0.40):
            sub = kept[(kept.confidence >= c) & (kept["rank"] <= k)]
            rules[f"top{k}_conf{c:.2f}"] = sub.groupby("mammogram").malignant_probability.max()
    return {name: s.reindex(mammograms).fillna(0.0) for name, s in rules.items()}


def pick_threshold(y, score, min_recall):
    best = None
    for t in np.unique(np.round(score, 4)):
        pred = score >= t
        recall = pred[y == 1].mean() if (y == 1).any() else 0.0
        if recall < min_recall:
            continue
        f1 = f1_score(y, pred, zero_division=0)
        if best is None or f1 > best[1]:
            best = (float(t), float(f1), float(recall), float(y[pred].mean()) if pred.any() else 0.0)
    return best


def bootstrap(y, score, threshold, n=2000, seed=42):
    """95% intervals for F1 and AUC at a fixed threshold, resampling mammograms."""
    rng = np.random.default_rng(seed)
    f1s, aucs = [], []
    for _ in range(n):
        idx = rng.integers(0, len(y), len(y))
        if len(np.unique(y[idx])) < 2:
            continue
        f1s.append(f1_score(y[idx], score[idx] >= threshold, zero_division=0))
        aucs.append(roc_auc_score(y[idx], score[idx]))

    def interval(values):
        return [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]

    return {"f1_95ci": interval(f1s), "auc_95ci": interval(aucs), "resamples": len(f1s)}


def load_truth(eval_dir, manifest=None, raw_root=None):
    if (eval_dir / "truth.csv").exists():
        return pd.read_csv(eval_dir / "truth.csv", index_col=0)["truth"]
    if manifest is None or raw_root is None:
        raise SystemExit("No truth.csv: pass --manifest and --raw-root")
    from .detector_eval import validation_cohort
    val, _, counts = validation_cohort(manifest, raw_root)
    print("rebuilt validation truth:", counts)
    return val.groupby("mammogram").label.apply(lambda x: int(x.eq("malignant").any())).rename("truth")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--eval-dir", type=Path, required=True, help="detector_eval output (boxes.csv, truth.csv)")
    ap.add_argument("--detector", required=True, help="detector name inside boxes.csv")
    ap.add_argument("--min-recall", type=float, default=0.80)
    ap.add_argument("--conf", type=float, default=0.10)
    ap.add_argument("--max-boxes", type=int, default=10)
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--raw-root", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    truth = load_truth(a.eval_dir, a.manifest, a.raw_root)
    boxes = pd.read_csv(a.eval_dir / "boxes.csv")
    boxes = boxes[boxes.detector.eq(a.detector)]
    y = truth.to_numpy()
    table = []
    scores = rule_scores(boxes, truth.index, a.conf, a.max_boxes)
    for name, score in scores.items():
        s = score.to_numpy()
        choice = pick_threshold(y, s, a.min_recall)
        row = {"rule": name, "auc": float(roc_auc_score(y, s))}
        if choice:
            row.update(threshold=choice[0], f1=choice[1], recall=choice[2], precision=choice[3])
        table.append(row)
    table = pd.DataFrame(table).sort_values("f1", ascending=False, na_position="last")
    print(table.to_string(index=False))
    winner = table.iloc[0].to_dict()
    winner.update(bootstrap(y, scores[winner["rule"]].to_numpy(), winner["threshold"]))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({"split": "val", "mammograms": int(len(y)), "min_recall": a.min_recall,
                                 "box_filter": {"conf": a.conf, "max_boxes": a.max_boxes},
                                 "detector": a.detector, "frozen_rule": winner,
                                 "all_rules": table.to_dict(orient="records")}, indent=2))
    print("frozen:", winner)


if __name__ == "__main__":
    main()
