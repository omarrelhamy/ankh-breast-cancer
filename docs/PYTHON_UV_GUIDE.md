# Python and uv: setup, commands, and learning handoff

This migration packages the existing imaging code. It does not train models, change
thresholds, or reproduce the final M3 holdout. Keep using the saved results in
[M3 evidence](M3_RESULTS_AND_EVIDENCE.md). ANKH is a research prototype.

## The vocabulary

| Term | Meaning in this project |
| --- | --- |
| `.py` | A text file containing Python instructions. Functions can be imported and reused, or a script can run them from the terminal. |
| Notebook (`.ipynb`) | A document with code cells, explanations and saved outputs. Cell order and hidden state can affect execution. Use it to explore and explain; the supported pipeline now runs as scripts. |
| Virtual environment | A private Python installation area (`.venv`) for this project's packages, separate from other projects and Colab's notebook kernel. |
| Dependency | Another package our code needs, such as Torch, NumPy or OpenCV. Direct dependencies also bring transitive dependencies. |
| `pyproject.toml` | The project's packaging recipe: Python support, dependency bounds, installed commands, build and test settings. |
| `uv.lock` | The resolved versions, sources, platform conditions and package hashes. Commit it; do not edit it by hand. It locks software, not data, GPU hardware or random execution. |
| `uv sync --locked` | Create/update `.venv` to match the committed lock. Fail if the project recipe and lock disagree. |
| `uv run --locked ...` | Ensure that environment is synchronized, then execute a command inside it. No manual activation is needed. |

## Supported environment

Use uv **0.13.5** and Python **3.11**. Python is intentionally limited to the existing
CI target (`>=3.11,<3.12`) until other versions are tested. Linux and Windows are
lock targets. macOS is not covered by this lock.

Default `uv sync` selects the CPU group plus development tests. CPU pins preserve
the pre-migration Torch 2.15.0 / Torchvision 0.29.2 pair. CUDA 13.0 uses the available
Torch 2.14.1 / Torchvision 0.29.1 pair. The groups are mutually exclusive: they
cannot be installed together. GPU runtime behavior needs verification on a compatible
NVIDIA driver/device; a lock resolution alone does not verify GPU execution.

Use only `opencv-python`, which Ultralytics already requires. The previous requirements
installed both OpenCV distributions into the same `cv2` namespace. They are now reduced
to one provider. The Linux test environment supports this provider; on a minimal Linux
server an OpenCV import can require OS OpenGL libraries. If migrating an existing
environment with both OpenCV providers, repair shared files after sync using
`uv sync --locked --reinstall-package opencv-python`, or start with a fresh `.venv`.

The `notebook` extra adds Kaggle download and kernel tooling; the pipeline does not
download datasets at import time. Legacy `pip install -r vision/requirements.txt` is
available **from the repository root**, but pip does not apply uv's CPU/CUDA sources
or `uv.lock`; use uv for reproducibility.

## Windows setup (PowerShell)

Install Git for Windows first. Install uv following its official installer:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Open a new PowerShell window, then:

```powershell
git clone https://github.com/omarrelhamy/ankh-breast-cancer.git
cd ankh-breast-cancer
git switch chore/python-uv-migration
uv --version
uv python install 3.11
uv sync --locked
uv lock --check
uv run --locked pytest -q
uv run --locked python -m compileall -q vision
uv run --locked ankh-infer --help
```

If uv's version differs, install the pinned release with `uv self update 0.13.5`
for a standalone uv installation. The private repository requires your own GitHub
access; authenticate using your usual Git credential manager. Never put tokens in files.
No PowerShell virtual-environment activation or activation-policy change is needed.

## Standard commands (run from repository root)

First inspect command options without running models or accessing medical data:

```bash
uv run --locked ankh-prepare --help
uv run --locked ankh-train-detector --help
uv run --locked ankh-train-classifier --help
uv run --locked ankh-infer --help
uv run --locked ankh-evaluate --help
```

The same commands are available as `uv run --locked python -m vision.prepare_data`,
`vision.train_detector`, `vision.train_classifier`, `vision.pipeline`, and
`vision.evaluate`, respectively. Existing direct `python vision/<script>.py` commands
remain supported for the original preparation, training and inference modules.

Examples requiring your local artifacts:

```bash
# Inspect only; does not rebuild the prepared dataset.
uv run --locked ankh-prepare --root local/raw-cbis-ddsm --inspect
# Use an original validation JPEG, not an already enhanced detector image.
uv run --locked ankh-infer --config configs/inference.toml
# Optional detector/crop validation only, not full-pipeline or final holdout evaluation.
uv run --locked ankh-evaluate --config configs/validation.toml
```

Edit the example TOML paths first. `[options]` keys use Python names (`det_conf`,
`overlap_policy`); values pass through the original command-line type/choice checks.
Unknown keys fail. Paths are relative to the **working directory**, not the config
file. Explicit CLI values override config values, for example
`--config configs/validation.toml --out local/another-validation-run`. The evaluator
refuses existing output directories and records checkpoint hashes. It uses `split=val`,
detector metric confidence 0.001, and the saved classifier threshold, just as the optional
notebook validation cell did. It performs no threshold search and exposes no test option.
It does not calculate the frozen full-pipeline metrics or guarantee the identities of
user-supplied validation data; use the existing manifest/hash audits for provenance.

Future experiment reference only — **do not execute for this migration or restart the
completed M3 runs**:

```bash
uv run --locked ankh-prepare --root local/raw-cbis-ddsm --out local/prepared-new --seed 42 --overlap-policy test-priority
uv run --locked ankh-train-detector --data local/prepared-new/detector/dataset.yaml --model yolov8s.pt --project local/new-detector --name experiment-01 --epochs 50 --imgsz 1024 --batch 8 --device cpu
uv run --locked ankh-train-classifier --data local/prepared-new/classifier --out local/new-classifier --epochs 30 --batch 16 --workers 0
```

Preparation preserves the patient split/seed/audit manifest. Review overlap before
choosing `test-priority`; use a fresh dataset destination. New training uses fresh
run directories and existing resume guards; see [vision training notes](../vision/README.md).
Use Colab for full GPU training and retain resumable checkpoints in Drive. No training
command above was run as part of this migration.

## Colab GPU guidance

The existing [notebook](../notebooks/Ankh_Vision_Workflow.ipynb) is a **historical**
workflow, with an old branch and pip setup. Do not use Run all or interpret its saved
outputs as new uv verification. Keep its artifact history intact. For the new workflow:

1. Select **Runtime → Change runtime type → GPU**. Check `!nvidia-smi` and available
   Drive capacity. CUDA 13.0 requires a compatible driver; this environment has not
   verified a Colab GPU. If incompatible, stop GPU execution rather than silently
   changing dependencies or thresholds.
2. Use the notebook's existing read-only secret-based Git checkout pattern with the
   migration branch (or its reviewed commit SHA), then mount Drive using
   `from google.colab import drive; drive.mount('/content/drive')`.
3. Install uv in a notebook cell with `%pip install uv==0.13.5`. Run scripts as child
   processes using uv's managed Python 3.11; do not import them into Colab's potentially
   different kernel environment.

```python
from pathlib import Path
import subprocess
REPO = Path('/content/ankh-github-workflow')  # your authenticated checkout

def command(*args):
    subprocess.run(['uv', *args], cwd=REPO, check=True)

command('python', 'install', '3.11')
command('sync', '--locked', '--no-group', 'cpu', '--group', 'gpu')
command('run', '--locked', '--no-group', 'cpu', '--group', 'gpu',
        'python', '-c', 'import torch; print(torch.__version__, torch.cuda.is_available()); assert torch.cuda.is_available()')
command('run', '--locked', '--no-group', 'cpu', '--group', 'gpu', 'pytest', '-q')
command('run', '--locked', '--no-group', 'cpu', '--group', 'gpu', 'ankh-infer', '--help')
```

Repeat `--no-group cpu --group gpu` on **every** uv run in a GPU session; otherwise
uv's defaults will restore CPU packages. Add `--extra notebook` to sync/run if you need
Kaggle tools. Use `vision.baseline.verify_checkpoints` and `restore_prepared` for the
existing artifact audits, and keep raw data, manifests, images and weights private.
Copy configs into private working storage and use mounted Drive paths for fresh outputs.
Record `git rev-parse HEAD`, `uv --version`, `uv run ... python -V`, GPU information,
checkpoint hashes, and the committed lock with any future experiment. A runtime reset
loses `/content`; preserve `last.pt`, `best.pt`, settings and logs outside it. Do not
resume completed historical runs or execute the original final holdout.

## What changed and why

- `pyproject.toml`, `uv.lock`, `.python-version`: installable project, constrained
  runtime and resolved CPU/CUDA environments.
- `vision/__init__.py` and conditional relative imports: installed package imports
  alongside existing direct-script imports (including `imaging_qa.py`);
  model/preprocessing computations unchanged.
- `vision/config.py` and four existing CLIs: optional TOML configuration with the same
  argparse validation and explicit CLI precedence.
- `vision/evaluate.py`: moves notebook cell 19's optional detector/crop validation into
  a command, removing notebook state and Colab paths. Output records checkpoint identity.
- `vision/evaluate_validation_baseline.py`: archived one-off evaluator now runs only
  under its `main` guard. Importing it cannot install software, extract files or run models.
  Its historical body is preserved for provenance; use the new supported evaluator.
- `configs/`: editable path examples. No weights or patient information.
- Tests and CI: config precedence/errors, package import safety, synthetic validation
  execution, unchanged checkpoint threshold, and output protection. CI uses locked uv
  environments on Linux and Windows. `.gitignore` excludes local artifacts/build output.
- `vision/requirements.txt`: legacy pip bridge to the central project recipe. README,
  state and experiment records describe actual verification and remaining limits.

Notebook-only Drive mount, secret handling, interactive tables and optional export remain
notebook orchestration. Restoration/checkpoint audit already lived in `baseline.py`;
preparation and both trainers were already scripts. The historical full-pipeline validation
sweep and final evaluator are not substituted by the new component evaluator. No need
to rewrite them or rerun them to test packaging.

## A five-minute exercise without data or models

1. Run `uv sync --locked` and `uv run --locked pytest -q`.
2. Run `uv run --locked python -c "from vision.common import pad_box; print(pad_box((20,20,40,40),100,100))"`.
   The result is `(0, 0, 62, 62)`: padding also enforces the existing 64-pixel minimum
   around the crop centre before clipping at the image edge.
3. Run `uv run --locked ankh-prepare --help`. Find `--seed`, `--inspect` and `--config`.
4. Open `configs/prepare-inspect.toml`; identify the dataset path and Boolean inspection
   setting. Do not execute it until you have the private data. Change a copy, not history.
5. Explain back: `pyproject.toml` declares acceptable software; `uv.lock` records the
   resolved software; `uv sync` installs it; `uv run` uses it.

See [migration verification](../experiments/PYTHON_UV_MIGRATION.md) for measured results
and checks that could not be completed here.
