#!/usr/bin/env bash
# Phase 2 on Kaggle (GPU): retrain YOLOv8s on full-resolution, two-class data.
# Run from the repository root inside a Kaggle notebook with a GPU accelerator:
#   IMGSZ=1536 BATCH=4 bash experiments/kaggle/phase2.sh
# Inputs to attach: the Phase 1 notebook output, the CBIS-DDSM dataset, the baseline
# checkpoints (ankh_vision_baseline_v1.zip or its two best.pt files), and, to continue an
# interrupted run, the previous version of this notebook's output.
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
WORK=/kaggle/working
TEMP=/kaggle/temp
mkdir -p "$WORK/phase2" "$TEMP"
LOG="$WORK/phase2/phase2_${IMGSZ}.log"
exec > >(tee -a "$LOG") 2>&1
echo "commit $(git rev-parse HEAD)  run $RUN  imgsz $IMGSZ  batch $BATCH"

echo "== 1/6 environment (uv, locked, GPU group) =="
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
python -m pip install -q uv==0.13.9
uv python install 3.11
uv sync --locked --no-default-groups --group dev --group gpu
export PYTHONPATH=src
# Kaggle's Jupyter sets MPLBACKEND to its inline backend, which the venv's matplotlib
# rejects (Ultralytics then fails to load the dataset). Use the file-only backend.
export MPLBACKEND=Agg
# Unbuffered Python output so Kaggle shows progress lines while training runs.
export PYTHONUNBUFFERED=1
if ! uv run --no-sync python -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)"; then
  echo "DEVIATION: locked cu130 torch cannot see this GPU driver; installing torch 2.14.1 cu126 instead"
  uv pip install --python .venv torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cu126
fi
uv run --no-sync python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0))"

echo "== 2/6 inputs =="
DATA="$(find /kaggle/input -maxdepth 8 -path '*detector/dataset.yaml' 2>/dev/null | head -1 | xargs -r dirname | xargs -r dirname)"
RAW="$(find /kaggle/input -maxdepth 6 -type f -name 'mass_case_description_train_set.csv' 2>/dev/null | head -1 | xargs -r dirname | xargs -r dirname)"
[ -n "$DATA" ] || { echo "Phase 1 output not attached"; exit 1; }
[ -n "$RAW" ] || { echo "CBIS-DDSM not attached"; exit 1; }
echo "phase1 data: $DATA"; echo "raw: $RAW"
uv run --no-sync python - "$DATA" "$TEMP/baseline" <<'PY'
import sys, zipfile
from pathlib import Path
from vision.baseline import CHECKPOINTS, sha256, audit_prepared
data, dest = Path(sys.argv[1]), Path(sys.argv[2])
audit_prepared(data)
print("Phase 1 data audit passed")
dest.mkdir(parents=True, exist_ok=True)
wanted = {digest: (name, rel) for name, (rel, digest) in CHECKPOINTS.items()}
# The Kaggle dataset ankh-baseline-models holds the Drive zip as a file named "download".
candidates = [p for p in Path("/kaggle/input").rglob("*")
              if p.is_file() and "baseline" in str(p) and p.suffix != ".pt" and zipfile.is_zipfile(p)]
print("baseline candidates:", [str(p) for p in candidates] or "none")
for p in Path("/kaggle/input").rglob("*"):
    if p.is_file() and "baseline" in str(p):
        print("  baseline input file:", p, p.stat().st_size, "bytes, zip" if zipfile.is_zipfile(p) else "")
for z in candidates:
    if True:
        with zipfile.ZipFile(z) as archive:
            print("  members ending .pt:", [m for m in archive.namelist() if m.endswith(".pt")])
            for member in archive.namelist():
                if member.endswith(".pt"):
                    archive.extract(member, dest / "zip")
found = {}
# The Drive zip stores models/detector_best.pt and models/classifier_best.pt, so match any
# .pt file by hash, not by the name best.pt.
for path in [*Path("/kaggle/input").rglob("*best.pt"), *(dest / "zip").rglob("*.pt")]:
    digest = sha256(path)
    print("  found", path, digest[:16], "(known)" if digest in wanted else "(hash not in CHECKPOINTS)")
    if digest in wanted:
        found[wanted[digest][0]] = path
for name, path in found.items():
    target = dest / f"{name}.pt"
    target.write_bytes(path.read_bytes())
    print("verified baseline", name, "->", target)
missing = set(CHECKPOINTS) - set(found)
print("MISSING baseline checkpoints:", sorted(missing) if missing else "none")
PY

echo "== 3/6 working copy of detector data =="
if [ ! -f "$TEMP/phase1/detector/dataset.yaml" ]; then
  mkdir -p "$TEMP/phase1"
  cp -r "$DATA/detector" "$TEMP/phase1/"
fi
cat "$TEMP/phase1/detector/dataset.yaml"

echo "== 4/6 train (stops after ${TRAIN_HOURS} h; resumes next version) =="
PREV="$(find /kaggle/input -maxdepth 10 -path "*runs/detector/$RUN/weights/last.pt" 2>/dev/null | head -1)"
RUNDIR="$WORK/runs/detector/$RUN"
STATUS=0
if [ -n "$PREV" ] && [ ! -f "$RUNDIR/weights/last.pt" ]; then
  echo "resuming from $PREV"
  mkdir -p "$WORK/runs/detector"
  cp -r "$(dirname "$(dirname "$PREV")")" "$RUNDIR"
fi
if [ -f "$RUNDIR/weights/last.pt" ]; then
  uv run --no-sync python -m vision.train_detector \
    --data "$TEMP/phase1/detector/dataset.yaml" --project "$WORK/runs/detector" --name "$RUN" \
    --resume "$RUNDIR/weights/last.pt" --time-budget-hours "$TRAIN_HOURS" || STATUS=$?
else
  uv run --no-sync python -m vision.train_detector \
    --data "$TEMP/phase1/detector/dataset.yaml" --project "$WORK/runs/detector" --name "$RUN" \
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
[ -f "$TEMP/baseline/detector.pt" ] && DETS=(--detector "old=$TEMP/baseline/detector.pt@1024" "${DETS[@]}")
[ -f "$TEMP/baseline/classifier.pt" ] || { echo "Baseline classifier missing: cannot compute whole-system F1"; exit 0; }
uv run --no-sync python -m vision.detector_eval --raw-root "$RAW" --manifest "$DATA/manifest.csv" \
  --classifier "$TEMP/baseline/classifier.pt" "${DETS[@]}" --out "$WORK/phase2/eval_${IMGSZ}"

echo "== 6/6 done =="
du -sh "$WORK/runs" "$WORK/phase2"
