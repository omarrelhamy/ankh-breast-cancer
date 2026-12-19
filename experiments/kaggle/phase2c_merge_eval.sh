#!/usr/bin/env bash
# Phase 2c on Kaggle (GPU): one evaluation of both detectors and their merge on the
# 348 validation mammograms, with the same classifier and rule as Phase 2.
#   bash experiments/kaggle/phase2c_merge_eval.sh
# Inputs (under INPUT or WORK; paths are set in common.sh): Phase 1 output, CBIS-DDSM,
# the Phase 2 output (1536 detector) and the Phase 2b output (tile detector).
# Scoring classifier: CLASSIFIER=<path>, else the private Nov 2026 baseline classifier
# (ankh-baseline-models) when found. Without either this comparison step is skipped;
# it is not needed by Phases 3 to 5, which mine and score with their own classifier.
# Systems scored: old (Nov baseline), new (1536), tiles (tiled 1024), and merges:
#   split  = masses from new + calcifications from tiles
#   union  = every box from new and tiles
# Validation only; the test split is never read.
set -euo pipefail

source "$(dirname "$0")/common.sh"
mkdir -p "$WORK/phase2c"
exec > >(tee -a "$WORK/phase2c/phase2c.log") 2>&1
echo "commit $(git rev-parse HEAD)"

echo "== 1/3 environment (uv, locked, GPU group) =="
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
setup_env gpu
uv run --no-sync python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0))"

echo "== 2/3 inputs =="
DATA="${DATA:-$(find_phase1_data)}"
RAW="${RAW:-$(find_raw)}"
[ -n "$DATA" ] || { echo "Phase 1 output not found"; exit 1; }
[ -n "$RAW" ] || { echo "CBIS-DDSM not found"; exit 1; }
echo "phase1 data: $DATA"; echo "raw: $RAW"
uv run --no-sync python -c "import sys; from vision.baseline import audit_prepared; audit_prepared(sys.argv[1]); print('Phase 1 data audit passed')" "$DATA"
find_baseline "$SCRATCH/baseline"
NEW="${NEW:-$(find_one '*runs/detector/yolov8s_2class_1536/weights/best.pt')}"
TILES="${TILES:-$(find_one '*runs/calc/yolov8s_tiles_both_1024/weights/best.pt')}"
echo "1536 detector: ${NEW:-MISSING}"; echo "tile detector: ${TILES:-MISSING}"
[ -n "$NEW" ] && [ -n "$TILES" ] || { echo "Both detector outputs (Phase 2 and 2b) are needed"; exit 1; }
CLASSIFIER="${CLASSIFIER:-$SCRATCH/baseline/classifier.pt}"
[ -f "$CLASSIFIER" ] || { echo "No scoring classifier (baseline not available): Phase 2c skipped (optional)"; exit 0; }
DETS=(--detector "new=$NEW@1536" --detector "tiles=$TILES@tile1024")
[ -f "$SCRATCH/baseline/detector.pt" ] && DETS=(--detector "old=$SCRATCH/baseline/detector.pt@1024" "${DETS[@]}")

echo "== 3/3 evaluate on the 348 validation mammograms =="
uv run --no-sync python -m vision.detector_eval --raw-root "$RAW" --manifest "$DATA/manifest.csv" \
  --classifier "$CLASSIFIER" "${DETS[@]}" \
  --combine "split=new:0+tiles:1" --combine "union=new+tiles" \
  --out "$WORK/phase2c/eval"
echo "== done =="
