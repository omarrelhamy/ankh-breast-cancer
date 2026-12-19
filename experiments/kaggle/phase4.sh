#!/usr/bin/env bash
# Phase 4 (CPU, no accelerator): choose and freeze the mammogram decision rule
# on the 348 validation mammograms from the Phase 3 evaluation boxes.
#   bash experiments/kaggle/phase4.sh
# Inputs (under INPUT or WORK; paths are set in common.sh): the Phase 3 output
# (phase3/eval_3class_b4/boxes.csv), the Phase 1 output (manifest.csv) and CBIS-DDSM
# (to rebuild validation truth with identical images merged).
# On Kaggle it used Kaggle's own Python (PY=python: pandas, scikit-learn, OpenCV, no uv
# environment); elsewhere the default PY is the uv environment.
set -euo pipefail
# No uv environment yet (fresh Kaggle CPU notebook): use the system Python.
[ -d .venv ] || PY="${PY:-python}"
source "$(dirname "$0")/common.sh"
mkdir -p "$WORK/phase4"
exec > >(tee -a "$WORK/phase4/phase4.log") 2>&1
echo "commit $(git rev-parse HEAD)"
export PYTHONPATH=src PYTHONUNBUFFERED=1
EVAL="${EVAL:-$(find_one '*phase3/eval_3class_b4/boxes.csv' | xargs -r dirname)}"
DATA="${DATA:-$(find_phase1_data)}"
RAW="${RAW:-$(find_raw)}"
for v in EVAL DATA RAW; do [ -n "${!v}" ] || { echo "missing input: $v"; exit 1; }; echo "$v=${!v}"; done
for DET in split new tiles; do
  echo "== rules for $DET =="
  $PY -m vision.decision_rule --eval-dir "$EVAL" --detector "$DET" --manifest "$DATA/manifest.csv" \
    --raw-root "$RAW" --out "$WORK/phase4/frozen_rule_${DET}.json"
done
echo "== done =="
