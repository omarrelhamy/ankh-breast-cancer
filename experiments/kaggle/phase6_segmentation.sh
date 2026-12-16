#!/usr/bin/env bash
# Phase 6 (GPU T4, about 1-1.5 h): lesion outlines. Optional add-on; the frozen system
# (boxes, probabilities, threshold, decision) is not changed by this phase.
#   bash experiments/kaggle/phase6_segmentation.sh
# Inputs: CBIS-DDSM (RAW) and the project split manifest (MANIFEST, default: the one
# committed in configs/splits). Output in $WORK/phase6:
#   seg/crops.csv, seg/build_audit.json   one crop + radiologist ROI mask per lesion
#   seg/unet_best.pt                      U-Net, epoch chosen on validation Dice
#   seg/train_log.csv, seg/metrics_val.json, seg/metrics_test.json
# Nothing is tuned after training: the checkpoint is chosen on validation and the mask
# threshold is fixed at 0.5 before the test crops are scored (EVAL_TEST=0 skips test).
set -euo pipefail
source "$(dirname "$0")/common.sh"
mkdir -p "$WORK/phase6"
exec > >(tee -a "$WORK/phase6/phase6.log") 2>&1
echo "commit $(git rev-parse HEAD)"
nvidia-smi --query-gpu=name --format=csv || true
setup_env gpu
RAW="${RAW:-$(find_raw)}"
MANIFEST="${MANIFEST:-configs/splits/cbis_ddsm_split_manifest.csv}"
for v in RAW MANIFEST; do [ -e "${!v}" ] || { echo "missing input: $v"; exit 1; }; echo "$v=${!v}"; done
SEG="$WORK/phase6/seg"
if [ ! -f "$SEG/crops.csv" ]; then
  rm -rf "$SEG"
  $PY -m vision.lesion_segmentation build --raw "$RAW" --manifest "$MANIFEST" --out "$SEG"
fi
$PY -m vision.lesion_segmentation train --out "$SEG" --epochs "${EPOCHS:-40}" --batch "${BATCH:-32}" --workers "${WORKERS:-4}"
$PY -m vision.lesion_segmentation evaluate --out "$SEG" --split val
[ "${EVAL_TEST:-1}" = 1 ] && $PY -m vision.lesion_segmentation evaluate --out "$SEG" --split test
# Crops are rebuilt from CBIS-DDSM; keep only the small files in the notebook output.
rm -rf "$SEG/crops"
sha256sum "$SEG/unet_best.pt"
echo "== done =="
