#!/usr/bin/env bash
# Phase 2c on Kaggle (GPU): one evaluation of both detectors and their merge on the
# 348 validation mammograms, with the same classifier and rule as Phase 2.
#   bash experiments/kaggle/phase2c_merge_eval.sh
# Inputs to attach: ankh-phase1-data (Phase 1 output), CBIS-DDSM, ankh-baseline-models,
# ankh-phase2-yolo1536 output (1536 detector) and ankh-phase2b-tiles output (tile detector).
# Systems scored: old (Nov baseline), new (1536), tiles (tiled 1024), and merges:
#   split  = masses from new + calcifications from tiles
#   union  = every box from new and tiles
# Validation only; the test split is never read.
set -euo pipefail

WORK=/kaggle/working
TEMP=/kaggle/temp
mkdir -p "$WORK/phase2c" "$TEMP"
exec > >(tee -a "$WORK/phase2c/phase2c.log") 2>&1
echo "commit $(git rev-parse HEAD)"

echo "== 1/3 environment (uv, locked, GPU group) =="
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
python -m pip install -q uv==0.13.9
uv python install 3.11
uv sync --locked --no-default-groups --group dev --group gpu
export PYTHONPATH=src MPLBACKEND=Agg PYTHONUNBUFFERED=1
uv run --no-sync python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0))"

echo "== 2/3 inputs =="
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
NEW="$(find /kaggle/input -maxdepth 12 -path '*runs/detector/yolov8s_2class_1536/weights/best.pt' 2>/dev/null | head -1)"
TILES="$(find /kaggle/input -maxdepth 12 -path '*runs/calc/yolov8s_tiles_both_1024/weights/best.pt' 2>/dev/null | head -1)"
echo "1536 detector: ${NEW:-MISSING}"; echo "tile detector: ${TILES:-MISSING}"
[ -n "$NEW" ] && [ -n "$TILES" ] || { echo "Attach both detector notebook outputs"; exit 1; }
[ -f "$TEMP/baseline/classifier.pt" ] || { echo "Baseline classifier missing"; exit 1; }
DETS=(--detector "new=$NEW@1536" --detector "tiles=$TILES@tile1024")
[ -f "$TEMP/baseline/detector.pt" ] && DETS=(--detector "old=$TEMP/baseline/detector.pt@1024" "${DETS[@]}")

echo "== 3/3 evaluate on the 348 validation mammograms =="
uv run --no-sync python -m vision.detector_eval --raw-root "$RAW" --manifest "$DATA/manifest.csv" \
  --classifier "$TEMP/baseline/classifier.pt" "${DETS[@]}" \
  --combine "split=new:0+tiles:1" --combine "union=new+tiles" \
  --out "$WORK/phase2c/eval"
echo "== done =="
