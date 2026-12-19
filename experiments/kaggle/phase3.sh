#!/usr/bin/env bash
# Phase 3 on Kaggle (GPU T4): three-class EfficientNet-B4 (benign, malignant, normal).
# Run from the repository root:
#   DET_IMGSZ=1536 bash experiments/kaggle/phase3.sh
# Inputs (under INPUT or WORK; paths are set in common.sh): the Phase 1 output, CBIS-DDSM,
# the finished Phase 2 output (runs/detector/<run>/weights/best.pt) and, for the merged
# system, the Phase 2b tile detector output (runs/calc/yolov8s_tiles_both_1024/weights/best.pt).
# The Nov 2026 baseline is not needed. With the tile
# detector attached, crops are mined from the merged system (1536 masses + tile
# calcifications) and the final evaluation scores that system (Phase 2c "split").
set -euo pipefail

DET_IMGSZ="${DET_IMGSZ:-1536}"
source "$(dirname "$0")/common.sh"
mkdir -p "$WORK/phase3"
exec > >(tee -a "$WORK/phase3/phase3.log") 2>&1
echo "commit $(git rev-parse HEAD)  detector imgsz $DET_IMGSZ"

echo "== 1/5 environment =="
setup_env gpu
if ! uv run --no-sync python -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)"; then
  echo "DEVIATION: locked cu130 torch cannot see this GPU driver; installing torch 2.14.1 cu126 instead"
  uv pip install --python .venv torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cu126
fi

echo "== 2/5 inputs =="
DATA="${DATA:-$(find_phase1_data)}"
RAW="${RAW:-$(find_raw)}"
DET="${DET:-$(find_one "*runs/detector/yolov8s_2class_${DET_IMGSZ}/weights/best.pt")}"
TILES="${TILES:-$(find_one '*runs/calc/yolov8s_tiles_both_1024/weights/best.pt')}"
echo "TILES=${TILES:-not found (1536 detector only)}"
for v in DATA RAW DET; do [ -n "${!v}" ] || { echo "missing input: $v"; exit 1; }; echo "$v=${!v}"; done

echo "== 3/5 mine detector crops on train and val (IoU < 0.1 -> normal, cap 2x) =="
[ -d "$SCRATCH/phase3_crops" ] || uv run --no-sync python -m vision.mine_normal --data "$DATA" --raw-root "$RAW" \
  --detector "$DET" --imgsz "$DET_IMGSZ" ${TILES:+--tile-detector "$TILES"} --out "$SCRATCH/phase3_crops"
cp "$SCRATCH/phase3_crops/mined.csv" "$WORK/phase3/"

echo "== 4/5 train three-class B4 =="
RUN="$WORK/phase3/b4_3class"
if [ -f "$RUN/last.pt" ]; then RESUME=(--resume "$RUN/last.pt"); else RESUME=(); fi
uv run --no-sync python -m vision.train_classifier3 --data "$SCRATCH/phase3_crops" --out "$RUN" "${RESUME[@]}"

echo "== 5/5 whole-system result on the 348 validation mammograms (new classifier) =="
if [ -n "$TILES" ]; then
  uv run --no-sync python -m vision.detector_eval --raw-root "$RAW" --manifest "$DATA/manifest.csv" \
    --classifier "$RUN/best.pt" --detector "new=$DET@$DET_IMGSZ" --detector "tiles=$TILES@tile1024" \
    --combine "split=new:0+tiles:1" --out "$WORK/phase3/eval_3class_b4"
else
  uv run --no-sync python -m vision.detector_eval --raw-root "$RAW" --manifest "$DATA/manifest.csv" \
    --classifier "$RUN/best.pt" --detector "phase2=$DET@$DET_IMGSZ" --out "$WORK/phase3/eval_3class_b4"
fi
echo "== done =="
