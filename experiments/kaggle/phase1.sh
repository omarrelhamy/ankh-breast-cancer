#!/usr/bin/env bash
# Phase 1: full-resolution, two-class data with the frozen patient split.
# CPU only; no GPU needed. Run from the repository root (Kaggle notebook or any Linux
# shell; paths are set in common.sh):
#   bash experiments/kaggle/phase1.sh
# Needs: CBIS-DDSM under INPUT (or internet, then it is downloaded with kagglehub).
# The patient split is the committed configs/splits/cbis_ddsm_split_manifest.csv
# (sha256 c394cf92...); SPLIT_MANIFEST overrides it. The run stops if the hash differs.
set -euo pipefail
source "$(dirname "$0")/common.sh"

SPLIT_MANIFEST="${SPLIT_MANIFEST:-configs/splits/cbis_ddsm_split_manifest.csv}"
OUT="${OUT:-$WORK/phase1}"
mkdir -p "$OUT"
LOG="$OUT/phase1.log"
exec > >(tee -a "$LOG") 2>&1

echo "== 1/6 environment (uv, locked) =="
setup_env cpu

echo "== 2/6 find CBIS-DDSM =="
ROOT="${RAW:-$(find_raw)}"
if [ -z "$ROOT" ]; then
  echo "Dataset not attached; downloading awsaf49/cbis-ddsm-breast-cancer-image-dataset with kagglehub"
  ROOT="$(uv run --no-sync --with kagglehub python -c "import kagglehub;print(kagglehub.dataset_download('awsaf49/cbis-ddsm-breast-cancer-image-dataset'))" | tail -1)"
fi
echo "dataset root: $ROOT"; ls "$ROOT"

echo "== 3/6 frozen split manifest =="
[ -f "$SPLIT_MANIFEST" ] || { echo "Split manifest not found: $SPLIT_MANIFEST"; exit 1; }
cp "$SPLIT_MANIFEST" "$OUT/old_manifest.csv"
EXPECTED=c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925
if [ "$(sha256sum "$OUT/old_manifest.csv" | cut -d' ' -f1)" = "$EXPECTED" ]; then
  echo "manifest matches the frozen baseline hash"
else
  echo "STOP: $SPLIT_MANIFEST is not the frozen split (expected sha256 $EXPECTED)"; exit 1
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
