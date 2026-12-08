#!/usr/bin/env bash
# Phase 1 on Kaggle: full-resolution, two-class data with the existing patient split.
# CPU only; no GPU needed. Run from the repository root inside a Kaggle notebook:
#   bash experiments/kaggle/phase1.sh
# Needs: Kaggle internet ON, the CBIS-DDSM dataset added as input (or it is downloaded),
# and the existing manifest.csv attached as a dataset (or SPLIT_MANIFEST_ID = its Drive
# file ID, shared by link).
set -euo pipefail

SPLIT_MANIFEST_ID="${SPLIT_MANIFEST_ID:-1JfOX8atIgInKbiMp5jbiXMctacvGnvy2}"
OUT="${OUT:-/kaggle/working/phase1}"
mkdir -p "$OUT"
LOG="$OUT/phase1.log"
exec > >(tee -a "$LOG") 2>&1

echo "== 1/6 environment (uv, locked) =="
python -m pip install -q uv==0.13.9
uv python install 3.11
uv sync --locked
export PYTHONPATH=src

echo "== 2/6 find CBIS-DDSM =="
ROOT="$(find /kaggle/input -maxdepth 6 -type f -name 'mass_case_description_train_set.csv' 2>/dev/null | head -1 | xargs -r dirname | xargs -r dirname)"
if [ -z "$ROOT" ]; then
  echo "Dataset not attached; downloading awsaf49/cbis-ddsm-breast-cancer-image-dataset with kagglehub"
  ROOT="$(uv run --no-sync --with kagglehub python -c "import kagglehub;print(kagglehub.dataset_download('awsaf49/cbis-ddsm-breast-cancer-image-dataset'))" | tail -1)"
fi
echo "dataset root: $ROOT"; ls "$ROOT"

echo "== 3/6 existing split manifest =="
ATTACHED="$(find /kaggle/input -maxdepth 6 -type f -name 'manifest.csv' 2>/dev/null | head -1)"
if [ -n "$ATTACHED" ]; then
  echo "using attached $ATTACHED"; cp "$ATTACHED" "$OUT/old_manifest.csv"
else
uv run --no-sync python - "$SPLIT_MANIFEST_ID" "$OUT/old_manifest.csv" <<'PY'
import sys, urllib.request
file_id, dest = sys.argv[1], sys.argv[2]
url = f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"
data = urllib.request.urlopen(url, timeout=120).read()
if not data.startswith(b"split,") and b"patient_id" not in data[:300]:
    raise SystemExit("Could not download manifest.csv: is the Drive file shared as 'Anyone with the link'?")
open(dest, "wb").write(data)
print("saved", dest, len(data), "bytes")
PY
fi
sha256sum "$OUT/old_manifest.csv"
EXPECTED=c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925
if [ "$(sha256sum "$OUT/old_manifest.csv" | cut -d' ' -f1)" = "$EXPECTED" ]; then
  echo "manifest matches the frozen baseline hash"
else
  echo "WARNING: manifest hash differs from the frozen baseline ($EXPECTED)"
fi

echo "== 4/6 prepare full-resolution two-class data =="
uv run --no-sync python -m vision.prepare_data --root "$ROOT" --out "$OUT/data" \
  --split-manifest "$OUT/old_manifest.csv" --detector-classes two

echo "== 5/6 audits =="
uv run --no-sync python - "$OUT" <<'PY'
import json, sys
from pathlib import Path
import pandas as pd
from vision.baseline import audit_prepared
out = Path(sys.argv[1])
m = audit_prepared(out / "data")
diff = json.loads((out / "data" / "split_diff.json").read_text())
old = pd.read_csv(out / "old_manifest.csv", dtype=str)
report = {
    "baseline_audit": "passed",
    "patients_identical_per_split": diff["patients_identical"],
    "patients_per_split_old": old.groupby("split").patient_id.nunique().to_dict(),
    "patients_per_split_new": m.groupby("split").patient_id.nunique().to_dict(),
    "lesions_by_type_and_split": m.groupby(["split", "abnormality_type"]).size().unstack(fill_value=0).to_dict(),
    "image_long_side_px": {"min": int(m[["W", "H"]].max(axis=1).min()), "median": float(m[["W", "H"]].max(axis=1).median())},
}
(out / "phase1_report.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
PY

echo "== 6/6 DICOM check (about 20 TCIA originals) =="
uv run --no-sync --with pydicom python experiments/scripts/dicom_check.py \
  --manifest "$OUT/data/manifest.csv" --jpeg-root "$ROOT/jpeg" --out "$OUT/dicom_check.json" --n 20 || \
  echo "DICOM check failed; see log. Phase 1 data is still valid."

echo "== done =="
echo "Commit: $(git rev-parse HEAD)"
du -sh "$OUT/data"
