# Shared settings for the phase scripts. Sourced, not run.
# Defaults match Kaggle; override them to run anywhere else, for example:
#   WORK=$PWD/local/run INPUT=$PWD/local/input SCRATCH=$PWD/local/scratch bash experiments/kaggle/phase1.sh
#   WORK    where each phase writes its output (Kaggle: /kaggle/working)
#   INPUT   where the inputs are searched: CBIS-DDSM and earlier phase outputs (Kaggle: /kaggle/input)
#   SCRATCH large temporary files that are not kept (Kaggle: /kaggle/temp)
# Earlier phase outputs are searched in both INPUT and WORK, so one WORK folder can
# carry a whole local run (see run_all.sh). Any single input can also be given
# directly with its own variable (RAW, DATA, NEW, TILES, CLS, RULE, ...).
WORK="${WORK:-/kaggle/working}"
INPUT="${INPUT:-/kaggle/input}"
SCRATCH="${SCRATCH:-/kaggle/temp}"
PY="${PY:-uv run --no-sync python}"
mkdir -p "$WORK" "$SCRATCH"
export WORK INPUT SCRATCH

# find_one PATTERN [MAXDEPTH]: first file whose path matches PATTERN in INPUT or WORK.
find_one() {
  find "$INPUT" "$WORK" -maxdepth "${2:-12}" -path "$1" 2>/dev/null | head -1
}

# CBIS-DDSM root: the folder that holds csv/ and jpeg/.
find_raw() {
  find_one '*/mass_case_description_train_set.csv' 8 | xargs -r dirname | xargs -r dirname
}

# Phase 1 data folder (holds manifest.csv and detector/dataset.yaml).
find_phase1_data() {
  find_one '*phase1/data/detector/dataset.yaml' | xargs -r dirname | xargs -r dirname
}

# uv environment. Installs the pinned uv when it is missing or another version; GROUPS=gpu for the CUDA build.
setup_env() {
  # Kaggle images ship their own uv; install the pinned one when it differs (pyproject needs 0.13.5+).
  if [ "$(uv --version 2>/dev/null | cut -d' ' -f2)" != 0.13.9 ]; then
    python -m pip install -q uv==0.13.9
    export PATH="$(python -c 'import sysconfig; print(sysconfig.get_path("scripts"))'):$PATH"
    hash -r
  fi
  uv --version
  uv python install 3.11
  if [ "${1:-cpu}" = gpu ]; then
    uv sync --locked --no-default-groups --group dev --group gpu
  else
    uv sync --locked
  fi
  export PYTHONPATH=src MPLBACKEND=Agg PYTHONUNBUFFERED=1
}

# Optional Nov 2026 baseline checkpoints (private, used only for comparison).
# Copies them to $1/detector.pt and $1/classifier.pt when found by hash in
# BASELINE_DIR, INPUT or a baseline zip there. Never fails.
find_baseline() {
  $PY experiments/scripts/find_baseline.py --search "${BASELINE_DIR:-$INPUT}" --dest "$1" || true
}
