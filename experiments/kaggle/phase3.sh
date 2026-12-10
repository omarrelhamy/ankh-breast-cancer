#!/usr/bin/env bash
# Phase 3 on Kaggle (GPU T4): three-class EfficientNet-B4 (benign, malignant, normal).
# Run from the repository root:
#   DET_IMGSZ=1536 bash experiments/kaggle/phase3.sh
# Inputs to attach: the Phase 1 output, the CBIS-DDSM dataset, the finished Phase 2 output
# (runs/detector/<run>/weights/best.pt) and, for the merged system, the Phase 2b tile
# detector output (runs/calc/yolov8s_tiles_both_1024/weights/best.pt). With the tile
# detector attached, crops are mined from the merged system (1536 masses + tile
# calcifications) and the final evaluation scores that system (Phase 2c "split").
set -euo pipefail

DET_IMGSZ="${DET_IMGSZ:-1536}"
WORK=/kaggle/working
TEMP=/kaggle/temp
mkdir -p "$WORK/phase3" "$TEMP"
exec > >(tee -a "$WORK/phase3/phase3.log") 2>&1
echo "commit $(git rev-parse HEAD)  detector imgsz $DET_IMGSZ"

echo "== 1/5 environment =="
python -m pip install -q uv==0.13.9
uv python install 3.11
uv sync --locked --no-default-groups --group dev --group gpu
export PYTHONPATH=src MPLBACKEND=Agg PYTHONUNBUFFERED=1
if ! uv run --no-sync python -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)"; then
  echo "DEVIATION: locked cu130 torch cannot see this GPU driver; installing torch 2.14.1 cu126 instead"
  uv pip install --python .venv torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cu126
fi

echo "== 2/5 inputs =="
DATA="$(find /kaggle/input -maxdepth 8 -path '*detector/dataset.yaml' 2>/dev/null | head -1 | xargs -r dirname | xargs -r dirname)"
RAW="$(find /kaggle/input -maxdepth 6 -type f -name 'mass_case_description_train_set.csv' 2>/dev/null | head -1 | xargs -r dirname | xargs -r dirname)"
DET="$(find /kaggle/input -maxdepth 10 -path "*runs/detector/yolov8s_2class_${DET_IMGSZ}/weights/best.pt" 2>/dev/null | head -1)"
TILES="$(find /kaggle/input -maxdepth 12 -path '*runs/calc/yolov8s_tiles_both_1024/weights/best.pt' 2>/dev/null | head -1)"
echo "TILES=${TILES:-not attached (1536 detector only)}"
for v in DATA RAW DET; do [ -n "${!v}" ] || { echo "missing input: $v"; exit 1; }; echo "$v=${!v}"; done
uv run --no-sync python - "$TEMP/baseline" <<'PY'
import sys, zipfile
from pathlib import Path
from vision.baseline import CHECKPOINTS, sha256
dest = Path(sys.argv[1]); dest.mkdir(parents=True, exist_ok=True)
wanted = {digest: name for name, (_, digest) in CHECKPOINTS.items()}
for z in [p for p in Path("/kaggle/input").rglob("*")
          if p.is_file() and "baseline" in str(p) and p.suffix != ".pt" and zipfile.is_zipfile(p)]:
    if True:
        with zipfile.ZipFile(z) as archive:
            for m in archive.namelist():
                if m.endswith("best.pt"):
                    archive.extract(m, dest / "zip")
for p in [*Path("/kaggle/input").rglob("best.pt"), *(dest / "zip").rglob("best.pt")]:
    name = wanted.get(sha256(p))
    if name:
        (dest / f"{name}.pt").write_bytes(p.read_bytes()); print("verified baseline", name)
PY

echo "== 3/5 mine detector crops on train and val (IoU < 0.1 -> normal, cap 2x) =="
[ -d "$TEMP/phase3_crops" ] || uv run --no-sync python -m vision.mine_normal --data "$DATA" --raw-root "$RAW" \
  --detector "$DET" --imgsz "$DET_IMGSZ" ${TILES:+--tile-detector "$TILES"} --out "$TEMP/phase3_crops"
cp "$TEMP/phase3_crops/mined.csv" "$WORK/phase3/"

echo "== 4/5 train three-class B4 =="
RUN="$WORK/phase3/b4_3class"
if [ -f "$RUN/last.pt" ]; then RESUME=(--resume "$RUN/last.pt"); else RESUME=(); fi
uv run --no-sync python -m vision.train_classifier3 --data "$TEMP/phase3_crops" --out "$RUN" "${RESUME[@]}"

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
