#!/usr/bin/env bash
# Phase 2b on Kaggle (GPU): YOLOv8s on full-resolution tiles. Default CLASSES=both
# (mass + calcification, so its masses can be compared with the 1536 px detector);
# CLASSES=calc trains calcifications only.
# Run from the repository root inside a Kaggle notebook ("GPU T4 x2"; not P100):
#   bash experiments/kaggle/phase2b_calc_tiles.sh
# Inputs: the Phase 1 notebook output (ankh-phase1-data); to resume, also this
# notebook's previous output. Training stops after the first epoch past TRAIN_HOURS
# with a resumable last.pt. Only train/val tiles are built; test is never read.
# Evaluation together with the 1536 mass detector is a separate step (not here yet).
set -euo pipefail

TILE="${TILE:-1024}"
IMGSZ="${IMGSZ:-$TILE}"
BATCH="${BATCH:-16}"
EPOCHS="${EPOCHS:-80}"
PATIENCE="${PATIENCE:-20}"
NEG_RATIO="${NEG_RATIO:-1.0}"
CLASSES="${CLASSES:-both}"
TRAIN_HOURS="${TRAIN_HOURS:-10.5}"
RUN="yolov8s_tiles_${CLASSES}_${TILE}"
WORK=/kaggle/working
TEMP=/kaggle/temp
mkdir -p "$WORK/phase2b" "$TEMP"
exec > >(tee -a "$WORK/phase2b/phase2b_${TILE}.log") 2>&1
echo "commit $(git rev-parse HEAD)  run $RUN  tile $TILE  imgsz $IMGSZ  batch $BATCH"

echo "== 1/4 environment (uv, locked, GPU group) =="
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
python -m pip install -q uv==0.13.9
uv python install 3.11
uv sync --locked --no-default-groups --group dev --group gpu
export PYTHONPATH=src MPLBACKEND=Agg PYTHONUNBUFFERED=1
uv run --no-sync python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0))"

echo "== 2/4 build tiles ($CLASSES) from Phase 1 data =="
SRC="$(find /kaggle/input -maxdepth 8 -path '*phase1/data/detector/dataset.yaml' 2>/dev/null | head -1 | xargs -r dirname)"
[ -n "$SRC" ] || { echo "Phase 1 output not attached"; exit 1; }
TILES="$TEMP/tiles_${CLASSES}_${TILE}"
EXTRA=(); [ "$CLASSES" = both ] && EXTRA=(--with-masses)
if [ ! -f "$TILES/dataset.yaml" ]; then
  uv run --no-sync python -m vision.make_calc_tiles --src "$SRC" --out "$TILES" \
    --size "$TILE" --neg-ratio "$NEG_RATIO" "${EXTRA[@]}"
fi
cp "$TILES/tiles_audit.json" "$WORK/phase2b/"

echo "== 3/4 train (stops after ${TRAIN_HOURS} h; resumes next version) =="
PREV="$(find /kaggle/input -maxdepth 10 -path "*runs/calc/$RUN/weights/last.pt" 2>/dev/null | head -1)"
RUNDIR="$WORK/runs/calc/$RUN"
STATUS=0
if [ -n "$PREV" ] && [ ! -f "$RUNDIR/weights/last.pt" ]; then
  echo "resuming from $PREV"
  mkdir -p "$WORK/runs/calc"
  cp -r "$(dirname "$(dirname "$PREV")")" "$RUNDIR"
fi
if [ -f "$RUNDIR/weights/last.pt" ]; then
  uv run --no-sync python -m vision.train_detector --data "$TILES/dataset.yaml" \
    --project "$WORK/runs/calc" --name "$RUN" --resume "$RUNDIR/weights/last.pt" \
    --time-budget-hours "$TRAIN_HOURS" || STATUS=$?
else
  uv run --no-sync python -m vision.train_detector --data "$TILES/dataset.yaml" \
    --project "$WORK/runs/calc" --name "$RUN" --model yolov8s.pt --imgsz "$IMGSZ" \
    --batch "$BATCH" --epochs "$EPOCHS" --patience "$PATIENCE" --workers 4 \
    --time-budget-hours "$TRAIN_HOURS" || STATUS=$?
fi

echo "== 4/4 summary =="
if [ "$STATUS" -ne 0 ] || [ -f "$RUNDIR/STOPPED_FOR_TIME" ]; then
  echo "TRAINING NOT FINISHED (exit $STATUS). Run a new version with this output attached to resume."
else
  echo "FINISHED: $RUNDIR/weights/best.pt"
fi
tail -3 "$RUNDIR/results.csv" 2>/dev/null || true
