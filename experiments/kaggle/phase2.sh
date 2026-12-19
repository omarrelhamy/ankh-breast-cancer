#!/usr/bin/env bash
# Phase 2 (GPU): retrain YOLOv8s on full-resolution, two-class data.
# Run from the repository root (Kaggle notebook with a GPU, or any GPU Linux shell;
# paths are set in common.sh):
#   IMGSZ=1536 BATCH=4 bash experiments/kaggle/phase2.sh
# Inputs (under INPUT or WORK): the Phase 1 output, CBIS-DDSM and, to continue an
# interrupted run, the previous output of this phase. Optional: the private Nov 2026
# baseline checkpoints (ankh-baseline-models); without them training still runs and
# only the old-vs-new validation comparison at the end is skipped.
# Training stops itself after the first epoch past TRAIN_HOURS (before Kaggle's 12-hour
# limit) with a resumable last.pt; the next version resumes from it.
# Use the "GPU T4 x2" accelerator: the locked CUDA 13 torch does not support P100 (Pascal).
set -euo pipefail

IMGSZ="${IMGSZ:-1536}"
BATCH="${BATCH:-4}"
EPOCHS="${EPOCHS:-100}"
PATIENCE="${PATIENCE:-20}"
TRAIN_HOURS="${TRAIN_HOURS:-10.5}"
CACHE="${CACHE:-disk}"
RUN="yolov8s_2class_${IMGSZ}"
source "$(dirname "$0")/common.sh"
mkdir -p "$WORK/phase2"
LOG="$WORK/phase2/phase2_${IMGSZ}.log"
exec > >(tee -a "$LOG") 2>&1
echo "commit $(git rev-parse HEAD)  run $RUN  imgsz $IMGSZ  batch $BATCH"

echo "== 1/6 environment (uv, locked, GPU group) =="
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
# setup_env also sets MPLBACKEND=Agg (Kaggle's inline backend breaks Ultralytics) and
# PYTHONUNBUFFERED=1 (progress lines show while training runs).
setup_env gpu
if ! uv run --no-sync python -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)"; then
  echo "DEVIATION: locked cu130 torch cannot see this GPU driver; installing torch 2.14.1 cu126 instead"
  uv pip install --python .venv torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cu126
fi
uv run --no-sync python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0))"

echo "== 2/6 inputs =="
DATA="${DATA:-$(find_phase1_data)}"
RAW="${RAW:-$(find_raw)}"
[ -n "$DATA" ] || { echo "Phase 1 output not found"; exit 1; }
[ -n "$RAW" ] || { echo "CBIS-DDSM not found"; exit 1; }
echo "phase1 data: $DATA"; echo "raw: $RAW"
uv run --no-sync python -c "import sys; from vision.baseline import audit_prepared; audit_prepared(sys.argv[1]); print('Phase 1 data audit passed')" "$DATA"
find_baseline "$SCRATCH/baseline"

echo "== 3/6 working copy of detector data =="
if [ ! -f "$SCRATCH/phase1/detector/dataset.yaml" ]; then
  mkdir -p "$SCRATCH/phase1"
  cp -r "$DATA/detector" "$SCRATCH/phase1/"
fi
cat "$SCRATCH/phase1/detector/dataset.yaml"

echo "== 4/6 train (stops after ${TRAIN_HOURS} h; resumes next version) =="
PREV="$(find "$INPUT" -maxdepth 10 -path "*runs/detector/$RUN/weights/last.pt" 2>/dev/null | head -1)"
RUNDIR="$WORK/runs/detector/$RUN"
STATUS=0
if [ -n "$PREV" ] && [ ! -f "$RUNDIR/weights/last.pt" ]; then
  echo "resuming from $PREV"
  mkdir -p "$WORK/runs/detector"
  cp -r "$(dirname "$(dirname "$PREV")")" "$RUNDIR"
fi
if [ -f "$RUNDIR/weights/last.pt" ]; then
  uv run --no-sync python -m vision.train_detector \
    --data "$SCRATCH/phase1/detector/dataset.yaml" --project "$WORK/runs/detector" --name "$RUN" \
    --resume "$RUNDIR/weights/last.pt" --time-budget-hours "$TRAIN_HOURS" || STATUS=$?
else
  uv run --no-sync python -m vision.train_detector \
    --data "$SCRATCH/phase1/detector/dataset.yaml" --project "$WORK/runs/detector" --name "$RUN" \
    --model yolov8s.pt --imgsz "$IMGSZ" --batch "$BATCH" --epochs "$EPOCHS" --patience "$PATIENCE" \
    --cache "$CACHE" --workers 4 --time-budget-hours "$TRAIN_HOURS" || STATUS=$?
fi
if [ "$STATUS" -ne 0 ] || [ -f "$RUNDIR/STOPPED_FOR_TIME" ]; then
  echo "TRAINING NOT FINISHED (exit $STATUS). Save this version, then run a new version with this output attached to resume."
  tail -3 "$RUNDIR/results.csv" 2>/dev/null || true
  exit 0
fi

echo "== 5/6 evaluate on the 348 validation mammograms =="
DETS=(--detector "new=$RUNDIR/weights/best.pt@$IMGSZ")
[ -f "$SCRATCH/baseline/detector.pt" ] && DETS=(--detector "old=$SCRATCH/baseline/detector.pt@1024" "${DETS[@]}")
[ -f "$SCRATCH/baseline/classifier.pt" ] || { echo "Baseline classifier not available: whole-system comparison skipped (optional)"; exit 0; }
uv run --no-sync python -m vision.detector_eval --raw-root "$RAW" --manifest "$DATA/manifest.csv" \
  --classifier "$SCRATCH/baseline/classifier.pt" "${DETS[@]}" --out "$WORK/phase2/eval_${IMGSZ}"

echo "== 6/6 done =="
du -sh "$WORK/runs" "$WORK/phase2"
