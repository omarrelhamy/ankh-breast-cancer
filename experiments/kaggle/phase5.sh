#!/usr/bin/env bash
# Phase 5 (GPU T4): the single test-set run of the frozen imaging system.
#   bash experiments/kaggle/phase5.sh
# Inputs (under INPUT or WORK; paths are set in common.sh): Phase 1 output, CBIS-DDSM,
# Phase 2 (1536 detector), Phase 2b (tile detector), Phase 3 (b4_3class/best.pt) and
# Phase 4 (frozen_rule_split.json). Each can be given directly: DATA RAW NEW TILES CLS RULE.
# The test set was opened once on 10 Dec 2026 (F1 0.629); a re-run reproduces that result
# and must never be used for tuning.
# System: masses from the 1536 detector + calcifications from the tile detector (merged),
# three-class B4, frozen max_prob rule and threshold. Run once; do not tune on the result.
set -euo pipefail
source "$(dirname "$0")/common.sh"
mkdir -p "$WORK/phase5"
exec > >(tee -a "$WORK/phase5/phase5.log") 2>&1
echo "commit $(git rev-parse HEAD)"
nvidia-smi --query-gpu=name --format=csv
setup_env gpu
DATA="${DATA:-$(find_phase1_data)}"
RAW="${RAW:-$(find_raw)}"
NEW="${NEW:-$(find_one '*runs/detector/yolov8s_2class_1536/weights/best.pt')}"
TILES="${TILES:-$(find_one '*runs/calc/yolov8s_tiles_both_1024/weights/best.pt')}"
CLS="${CLS:-$(find_one '*phase3/b4_3class/best.pt')}"
RULE="${RULE:-$(find_one '*phase4/frozen_rule_split.json')}"
for v in DATA RAW NEW TILES CLS RULE; do [ -n "${!v}" ] || { echo "missing input: $v"; exit 1; }; echo "$v=${!v}"; done
OUT="$WORK/phase5/test_eval"
uv run --no-sync python -m vision.detector_eval --split test --frozen-rule "$RULE" \
  --raw-root "$RAW" --manifest "$DATA/manifest.csv" --classifier "$CLS" \
  --detector "new=$NEW@1536" --detector "tiles=$TILES@tile1024" --combine "split=new:0+tiles:1" --out "$OUT"
uv run --no-sync python - "$OUT" "$RULE" <<'PY'
import json, sys
from pathlib import Path
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score
from vision.decision_rule import bootstrap, rule_scores
out, rule = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())["frozen_rule"]
truth = pd.read_csv(out / "truth.csv", index_col=0)["truth"]
boxes = pd.read_csv(out / "boxes.csv")
score = rule_scores(boxes[boxes.detector.eq("split")], truth.index)["max_prob"].to_numpy()
y, t = truth.to_numpy(), rule["threshold"]
pred = score >= t
res = {"split": "test", "mammograms": int(len(y)), "malignant": int(y.sum()), "threshold": t,
       "f1": f1_score(y, pred), "recall": recall_score(y, pred), "precision": precision_score(y, pred),
       "specificity": float(((~pred) & (y == 0)).sum() / (y == 0).sum()), "auc": roc_auc_score(y, score)}
res.update(bootstrap(y, score, t))
(out / "test_result.json").write_text(json.dumps(res, indent=2))
print("TEST RESULT:", json.dumps(res))
PY
echo "== done =="
