#!/usr/bin/env bash
# Phase 4 on Kaggle (CPU, no accelerator): choose and freeze the mammogram decision rule
# on the 348 validation mammograms from the Phase 3 evaluation boxes.
#   bash experiments/kaggle/phase4.sh
# Inputs: ankh-phase3-classifier output (phase3/eval_3class_b4/boxes.csv), ankh-phase1-data
# (manifest.csv) and CBIS-DDSM (to rebuild validation truth with identical images merged).
# Uses Kaggle's own Python (pandas, scikit-learn, OpenCV): no GPU, no uv environment.
set -euo pipefail
WORK=/kaggle/working
mkdir -p "$WORK/phase4"
exec > >(tee -a "$WORK/phase4/phase4.log") 2>&1
echo "commit $(git rev-parse HEAD)"
export PYTHONPATH=src PYTHONUNBUFFERED=1
EVAL="$(find /kaggle/input -maxdepth 10 -path '*phase3/eval_3class_b4/boxes.csv' 2>/dev/null | head -1 | xargs -r dirname)"
DATA="$(find /kaggle/input -maxdepth 8 -path '*detector/dataset.yaml' 2>/dev/null | head -1 | xargs -r dirname | xargs -r dirname)"
RAW="$(find /kaggle/input -maxdepth 6 -type f -name 'mass_case_description_train_set.csv' 2>/dev/null | head -1 | xargs -r dirname | xargs -r dirname)"
for v in EVAL DATA RAW; do [ -n "${!v}" ] || { echo "missing input: $v"; exit 1; }; echo "$v=${!v}"; done
for DET in split new tiles; do
  echo "== rules for $DET =="
  python -m vision.decision_rule --eval-dir "$EVAL" --detector "$DET" --manifest "$DATA/manifest.csv" \
    --raw-root "$RAW" --out "$WORK/phase4/frozen_rule_${DET}.json"
done
echo "== done =="
