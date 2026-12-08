#!/usr/bin/env bash
# Phase 2 on Kaggle: retrain the YOLOv8s detector on the Phase 1 full-resolution,
# two-class data (0 = mass, 1 = calcification). Accelerator: GPU T4 x2 (one is used).
# Not P100: the locked CUDA 13 torch build does not support Pascal GPUs.
# Run from the repository root inside a Kaggle notebook:
#   bash experiments/kaggle/phase2.sh
# Inputs:
#   - the ankh-phase1-data notebook output attached as input (holds phase1/data/detector)
#   - optional: a previous ankh-phase2 output attached as input; if it holds an
#     unfinished run (STOPPED_FOR_TIME), training resumes from its weights/last.pt.
# Kaggle stops a session at 12 hours, so training stops itself after the first epoch
# that ends past TIME_BUDGET_HOURS and leaves a resumable last.pt in the output.
set -euo pipefail

NAME="${NAME:-yolov8s_fullres_2cls_2048}"
IMGSZ="${IMGSZ:-2048}"
BATCH="${BATCH:-4}"
EPOCHS="${EPOCHS:-80}"
PATIENCE="${PATIENCE:-20}"
WORKERS="${WORKERS:-4}"
TIME_BUDGET_HOURS="${TIME_BUDGET_HOURS:-10.5}"
OUT=/kaggle/working/phase2
PROJECT="$OUT/runs"
RUN="$PROJECT/$NAME"
mkdir -p "$OUT"
exec > >(tee -a "$OUT/phase2.log") 2>&1

echo "== 1/5 environment (uv, locked, CUDA torch) =="
nvidia-smi --query-gpu=name,memory.total --format=csv
python -m pip install -q uv==0.13.9
uv python install 3.11
# The locked "gpu" group: torch 2.14.1+cu130 instead of the default CPU build.
uv sync --locked --no-default-groups --group dev --group gpu
uv run --no-sync python -c "import torch;assert torch.cuda.is_available(), 'no CUDA';print('cuda', torch.version.cuda, torch.cuda.get_device_name(0))"
export PYTHONPATH=src

echo "== 2/5 find Phase 1 data =="
SRC_YAML="$(find /kaggle/input -maxdepth 8 -path '*phase1/data/detector/dataset.yaml' 2>/dev/null | head -1)"
[ -n "$SRC_YAML" ] || { echo "Phase 1 output not attached (no phase1/data/detector/dataset.yaml under /kaggle/input)"; exit 1; }
DET="$(dirname "$SRC_YAML")"
echo "detector data: $DET"
for s in train val; do echo "$s images: $(ls "$DET/images/$s" | wc -l)"; done
# Writable folder with links to the read-only input, at a fixed path, so a resumed run
# sees the same dataset file. train_detector.py sets `path:` to the YAML's own folder.
mkdir -p "$OUT/detector"
ln -sfn "$DET/images" "$OUT/detector/images"
ln -sfn "$DET/labels" "$OUT/detector/labels"
YAML="$OUT/detector/dataset.yaml"
sed "s#^path: .*#path: $OUT/detector#" "$SRC_YAML" | grep -v '^test:' > "$YAML"
cat "$YAML"

echo "== 3/5 resume check =="
PREV="$(find /kaggle/input -maxdepth 9 -path "*phase2/runs/$NAME/STOPPED_FOR_TIME" 2>/dev/null | head -1)"
RESUME=()
if [ -n "$PREV" ]; then
  cat "$PREV"
  mkdir -p "$PROJECT"
  cp -r "$(dirname "$PREV")" "$PROJECT/"
  RESUME=(--resume "$RUN/weights/last.pt")
  echo "resuming $NAME"
else
  echo "fresh run $NAME"
fi

echo "== 4/5 train =="
uv run --no-sync python -m vision.train_detector --data "$YAML" --model yolov8s.pt \
  --imgsz "$IMGSZ" --batch "$BATCH" --epochs "$EPOCHS" --patience "$PATIENCE" --device 0 \
  --workers "$WORKERS" --project "$PROJECT" --name "$NAME" \
  --time-budget-hours "$TIME_BUDGET_HOURS" "${RESUME[@]}"

echo "== 5/5 summary =="
if [ -f "$RUN/STOPPED_FOR_TIME" ]; then
  cat "$RUN/STOPPED_FOR_TIME"
  echo "NOT FINISHED: attach this notebook's output as input and run again to resume."
else
  echo "FINISHED: best weights at $RUN/weights/best.pt"
fi
tail -3 "$RUN/results.csv" || true
echo "Commit: $(git rev-parse HEAD)"
