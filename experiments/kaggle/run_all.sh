#!/usr/bin/env bash
# Reproduce the final imaging system end to end on one Linux machine with a GPU.
# Run from the repository root:
#   bash experiments/kaggle/run_all.sh
# Every phase writes into one WORK folder and finds the earlier phases there.
# Defaults (override any of them):
#   INPUT=local/input      put CBIS-DDSM here (Kaggle awsaf49/cbis-ddsm-breast-cancer-image-dataset);
#                          if it is missing, Phase 1 downloads it with kagglehub
#   WORK=local/run         outputs of every phase
#   SCRATCH=local/scratch  temporary copies, tiles and crops (can be deleted afterwards)
#   PHASES="1 2 2b 2c 3 4" phases to run, in order
#   RUN_TEST=0             set to 1 to add Phase 5, the test-set run. The test set was
#                          opened once on 10 Dec 2026; a re-run only reproduces that result.
# Expected time: about 20 GPU hours on a T4 (Phase 2 ~6 h, 2b ~6 h, 3 ~3 h, the rest < 1 h).
# On Kaggle each phase ran as its own notebook instead (see README.md in this folder).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
export INPUT="${INPUT:-$PWD/local/input}"
export WORK="${WORK:-$PWD/local/run}"
export SCRATCH="${SCRATCH:-$PWD/local/scratch}"
# Off Kaggle there is no 12-hour session limit: let training run to the end.
export TRAIN_HOURS="${TRAIN_HOURS:-1000}"
PHASES="${PHASES:-1 2 2b 2c 3 4}"
[ "${RUN_TEST:-0}" = 1 ] && PHASES="$PHASES 5"
mkdir -p "$INPUT" "$WORK" "$SCRATCH"
echo "INPUT=$INPUT WORK=$WORK SCRATCH=$SCRATCH PHASES=$PHASES"

need() { [ -n "$(find "$WORK" -path "$1" 2>/dev/null | head -1)" ] || { echo "STOP: $2"; exit 1; }; }

for phase in $PHASES; do
  echo; echo "########## Phase $phase ##########"
  case "$phase" in
    1)  bash "$HERE/phase1.sh"
        need '*phase1/data/detector/dataset.yaml' "Phase 1 produced no data" ;;
    2)  IMGSZ=1536 BATCH="${BATCH:-4}" CACHE="${CACHE:-none}" bash "$HERE/phase2.sh"
        need '*runs/detector/yolov8s_2class_1536/weights/best.pt' "Phase 2 detector not finished" ;;
    2b) bash "$HERE/phase2b_calc_tiles.sh"
        need '*runs/calc/yolov8s_tiles_both_1024/weights/best.pt' "Phase 2b tile detector not finished" ;;
    2c) bash "$HERE/phase2c_merge_eval.sh" ;;
    3)  DET_IMGSZ=1536 bash "$HERE/phase3.sh"
        need '*phase3/eval_3class_b4/boxes.csv' "Phase 3 evaluation missing" ;;
    4)  bash "$HERE/phase4.sh"
        need '*phase4/frozen_rule_split.json' "Phase 4 rule missing" ;;
    5)  bash "$HERE/phase5.sh" ;;
    *)  echo "unknown phase $phase"; exit 1 ;;
  esac
done
echo; echo "All requested phases finished. Outputs: $WORK"
