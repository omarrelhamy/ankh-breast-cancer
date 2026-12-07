# Task 3 engineering handoff: understand and reproduce the first experiment

The investigation found a development-set localization bottleneck, especially for
calcifications, plus classifier errors and false-positive proposal amplification.
Read the [diagnosis and preregistered protocol](TASK3A_DIAGNOSIS_AND_3B_PROTOCOL.md)
for evidence, ranked alternatives, precise gates and uncertainty. This is an engineering
experiment, not clinical validation. No GPU/model execution or training happened here.

## What changed, file by file

| File | Purpose |
| --- | --- |
| `configs/experiments/3b_tiled_validation_v1.toml` | Versioned paths, tile size, overlap, pass/time budgets. Default action is preflight on CPU. Copy into private storage for real paths. |
| `vision/tiling.py` | Tile windows cover every pixel without duplicate starts; offsets map tile boxes back to original coordinates. Cross-pass NMS merges duplicates. Adapter reuses the existing detector. |
| `vision/tiled_experiment.py` | Checks frozen manifest/checkpoint hashes, patient isolation, counts, original image dimensions/bytes; pairs baseline and candidate inference, logs runtime, resumes atomic records and refuses identity changes. No test-image path or training action. |
| `vision/experiment_metrics.py` | Greedy lesion matching, subgroup recall, binary image metrics, calibration and curve coordinates, paired patient bootstrap, acceptance gates; module CLI replays saved crop probabilities at .44. |
| `vision/tests/test_tiled_experiment.py` | Synthetic coverage, coordinates/NMS, pass budget, one-to-one matching, threshold boundary, leakage/hash rejection, overwrite/resume/partial protection, full paired run with fake models, no-model preflight and probability replay. |
| `.github/workflows/checks.yml` | Adds the new modules/command to import/help checks on Linux and Windows. |
| `pyproject.toml` | Adds `ankh-tiled-experiment`; dependencies and Python constraints unchanged. `uv.lock` was checked and needs no change because adding a script changes no dependency resolution. |
| `experiments/TASK3_VERIFICATION.md`, `task3a_evidence.json`, `runs.csv`, `PROJECT_STATE.md` | Actual checks, aggregate evidence and prepared-not-executed state. No medical images, per-patient predictions or weights. |

The historical pipeline, preprocessing, trainers, checkpoints and result records are
unchanged. This adapter calls the same `MammogramPipeline.predict` implementation.
Its experiment-only .36 image threshold is identical in both arms; the checkpoint's
.44 crop threshold and existing CLI defaults remain unchanged on disk.

## Why this experiment and how it works

A small calcification can shrink to only a few pixels when a full mammogram is resized
for a detector. For illustration,10pixels on a5000pixel-wide image become about2pixels
at1024width. A1024pixel tile can retain more local detail. This does not prove size
causes our errors: tiles also lose context and can create additional false alerts.

1. Load the original validation mammogram and apply the existing CLAHE once.
2. Baseline detects on that entire enhanced image. Candidate detects on the entire
   image plus overlapping1024pixel windows. Twenty-five percent overlap reduces
   edge cuts but does not guarantee an entire large lesion fits a window.
3. Add each window's x/y origin back to its boxes. **Non-maximum suppression (NMS)**
   removes highly overlapping duplicates, keeping the stronger score. A lesion seen
   in two tiles must not count as two successful detections.
4. Keep the same top10 cap and .05 detector filter; classify crops from the full
   enhanced mammogram using the unchanged B4. Larger candidate scores can displace
   global proposals under the cap, so candidate recall can also worsen.
5. Aggregate the maximum retained crop probability to a mammogram score. This is why
   one bad positive crop can turn a whole mammogram into a false alert. Compare both
   lesion-level localization and the complete pipeline, not just attractive crop F1.

**IoU** measures overlap divided by union of two boxes. A prediction must match an
unmatched annotation at IoU≥.5 to count as a detected lesion. **Recall/sensitivity**
counts how many positives were found. **Specificity** counts how many labeled negatives
were correctly rejected. **Precision** measures whether alerts were correct. **F1**
balances precision and recall at one threshold. **AUC** summarizes ranking across
thresholds; **average precision/PR** emphasizes positive-class retrieval. None alone
shows clinical usefulness. Detector “positive” means a lesion; classifier “positive”
means malignant. Unmatched boxes are not automatically healthy tissue.

**Calibration** asks whether predictions near .7 are positive about70% of the time.
Brier score and reliability bins assess this differently from AUC. Max aggregation
is not a calibrated patient cancer probability. ECE depends on binning and can be
unstable in small subgroups. No calibrator is fitted in this experiment.

**Paired comparison** evaluates both arms on the same mammograms. Multiple images
from one patient are correlated; the bootstrap resamples whole patients, carrying
all their images together. Its interval shows sampling uncertainty but cannot undo
repeated validation selection. Passing all gates and a positive interval still means
only a candidate for later independent evaluation, not automatic promotion.

## Windows: safe checks and saved-probability replay

Use the Windows Git/uv installation in the [uv guide](PYTHON_UV_GUIDE.md).
From a repository checkout with access to the private repository:

```powershell
git fetch origin
git switch experiment/3b-tiled-validation
uv sync --locked
uv lock --check
uv run --locked pytest -q
uv run --locked ankh-tiled-experiment --help
uv run --locked python -m vision.experiment_metrics --help
```

If testing the branch for the first time, `git switch --track origin/experiment/3b-tiled-validation`
is equivalent when the local branch does not yet exist. CPU is enough for tests.

Download the **saved validation** B4 prediction CSV from the diagnosis link into
`local/evidence/efficientnetb4_predictions.csv`, then run:

```powershell
uv run --locked python -m vision.experiment_metrics --csv local/evidence/efficientnetb4_predictions.csv --out local/evidence/replayed-crop-metrics.json
```

This reads existing probabilities; it does not load a model, adjust a threshold or
run the holdout. Expected all-crop F1 .726790450928382, AUC .8350187734668335,
TN165/FP70/FN33/TP137 at .44. Output refuses overwrite. It contains aggregate metrics,
not source crop identifiers. The CSV remains private. Do not substitute holdout rows.

Copy the example config, edit only your local paths, and freeze that copy before run:

```powershell
New-Item -ItemType Directory -Force local/config
Copy-Item configs/experiments/3b_tiled_validation_v1.toml local/config/3b.toml
# Edit prepared, raw_root, artifact_root, out in local/config/3b.toml.
uv run --locked ankh-tiled-experiment --config local/config/3b.toml --stage preflight
```

`artifact_root` must contain the baseline's `detector/.../weights/best.pt` and
`classifier/.../best.pt` layout. `prepared` supplies only the manifest; `raw_root`
contains `jpeg/<UID>/...`. Preflight prints counts/pass budget and hashes originals
without loading models. Private data are absent in the development workspace, so
actual-artifact preflight has **not** been claimed as passed.

## Colab: use the maintained Python project

Choose a GPU runtime. Check `nvidia-smi` and the CUDA13 driver requirement in the
[uv guide](PYTHON_UV_GUIDE.md). Use that guide's read-only Secret-based Git checkout,
select this branch/reviewed SHA, and mount Drive. Keep all models and data private.
The old notebook remains historical; do not Run all. Setup only:

```python
%pip install uv==0.13.5
from pathlib import Path
import subprocess
REPO = Path('/content/ankh-github-workflow')
def command(*args):
    subprocess.run(['uv', *args], cwd=REPO, check=True)
command('python', 'install', '3.11')
command('sync', '--locked', '--no-group', 'cpu', '--group', 'gpu')
command('run', '--locked', '--no-group', 'cpu', '--group', 'gpu', 'pytest', '-q')
```

Copy the versioned TOML to a private Drive location. Set `prepared` to the existing
prepared directory, `raw_root` to the original Kaggle JPEG dataset, `artifact_root`
to `/content/drive/MyDrive/Ankh_Grad_Project`, `out` to a **new** Drive experiment
folder, and `device = "cuda:0"`. Do not change these after execution starts.

```python
CONFIG = '/content/drive/MyDrive/Ankh_Grad_Project/private_configs/3b.toml'
command('run', '--locked', '--no-group', 'cpu', '--group', 'gpu',
        'ankh-tiled-experiment', '--config', CONFIG, '--stage', 'preflight')
```

**GPU execution boundary — prepared commands below were NOT run this session.**
Execute only after separate authorization for this single experiment. This performs
inference, not training; no model/optimizer checkpoint is created.

```python
command('run', '--locked', '--no-group', 'cpu', '--group', 'gpu',
        'ankh-tiled-experiment', '--config', CONFIG, '--stage', 'run')
# After interruption, use the SAME revision, environment, config and output:
command('run', '--locked', '--no-group', 'cpu', '--group', 'gpu',
        'ankh-tiled-experiment', '--config', CONFIG, '--stage', 'run', '--resume')
# Rebuild aggregate metrics from completed pairs without loading models:
command('run', '--locked', '--no-group', 'cpu', '--group', 'gpu',
        'ankh-tiled-experiment', '--config', CONFIG, '--stage', 'summarize')
```

Windows equivalents after explicit execution authorization:

```powershell
uv run --locked ankh-tiled-experiment --config local/config/3b.toml --stage run
uv run --locked ankh-tiled-experiment --config local/config/3b.toml --stage run --resume
uv run --locked ankh-tiled-experiment --config local/config/3b.toml --stage summarize
```

Those Windows commands use CPU by default and may be slow. GPU timing comparisons
must use one fixed GPU configuration; never compare a CPU baseline with a GPU candidate.
On Colab repeat `--no-group cpu --group gpu` on every invocation to avoid reinstalling
CPU Torch. There is no selected-experiment training command: zero epochs is intentional.

## How to verify and recognize failure

Read `status.json` first: partial is not complete. `metrics.json` appears only after
all355paired images. Check every acceptance gate and the paired uncertainty interval.
Read subtype lesion recall, unmatched proposals/image and image FP/FN together. A calc
recall gain with more image false alarms can fail the experiment. A higher F1 with an
interval spanning zero is inconclusive. The numerical gate code enforces that interval.

Hash/count/leakage errors mean stop and inspect data, not bypass the guard. Missing
GPU means stop, not silently change device. OOM means preserve completed pairs and
review memory before changing the protocol. Changing config/code invalidates resume;
create a separately registered experiment if the scientific method changes. No next
experiment or model promotion is launched automatically. CUDA/real-artifact execution
and performance improvement remain unverified at this handoff.

## What to practice and explain in a defense

Practice hypothesis-driven design, fixed controls, correct metric units, coordinate
transforms, patient leakage prevention, artifact hashing, environment locking, serial
resource budgets, atomic caching, structured logs and honest uncertainty reporting.
The key engineering choice is testing a plausible bottleneck cheaply before retraining.

A data-free exercise: run
`uv run --locked pytest -q vision/tests/test_tiled_experiment.py`, then open
`test_coordinate_offsets_nms_and_small_image_single_pass`. Explain why the fake detector
is called three times but returns only two merged boxes. This tests geometry and
protocol wiring; synthetic success does not prove better mammography accuracy.

Knowledge check:

1. What information does a tile's x/y offset add when mapping a predicted box back
   to the original image?
2. Why can a classifier's annotated-crop F1 improve while whole-mammogram pipeline
   F1 barely changes or worsens?
3. If calcification recall improves but image FP count rises, and the patient-bootstrap
   F1 interval includes zero, what decision does this protocol require and why?
