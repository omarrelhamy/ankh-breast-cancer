#!/usr/bin/env bash
# Phase 5 on Kaggle (GPU T4): the single test-set run of the frozen imaging system.
#   bash experiments/kaggle/phase5.sh
# Inputs: ankh-phase1-data, CBIS-DDSM, ankh-phase2-yolo1536, ankh-phase2b-tiles,
# ankh-phase3-classifier (b4_3class/best.pt) and ankh-phase4-rule (frozen_rule_split.json).
# System: masses from the 1536 detector + calcifications from the tile detector (merged),
# three-class B4, frozen max_prob rule and threshold. Run once; do not tune on the result.
set -euo pipefail
WORK=/kaggle/working
TEMP=/kaggle/temp
mkdir -p "$WORK/phase5" "$TEMP"
exec > >(tee -a "$WORK/phase5/phase5.log") 2>&1
echo "commit $(git rev-parse HEAD)"
nvidia-smi --query-gpu=name --format=csv
python -m pip install -q uv==0.13.9
uv python install 3.11
uv sync --locked --no-default-groups --group dev --group gpu
export PYTHONPATH=src MPLBACKEND=Agg PYTHONUNBUFFERED=1
f() { find /kaggle/input -maxdepth 12 -path "$1" 2>/dev/null | head -1; }
DATA="$(f '*detector/dataset.yaml' | xargs -r dirname | xargs -r dirname)"
RAW="$(f '*/mass_case_description_train_set.csv' | xargs -r dirname | xargs -r dirname)"
NEW="$(f '*runs/detector/yolov8s_2class_1536/weights/best.pt')"
TILES="$(f '*runs/calc/yolov8s_tiles_both_1024/weights/best.pt')"
CLS="$(f '*phase3/b4_3class/best.pt')"
RULE="$(f '*phase4/frozen_rule_split.json')"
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
