# Task 2 — Python / uv migration verification

Date: 2026-11-15. Engineering migration, not a model experiment.
Base: latest remote `main`, `ef97416a9c1996c5281fdfc3a4979f12f69b1b6b`,
verified by fetch before creating `chore/python-uv-migration`.

## Inspection and reuse

Inspected all existing Python modules, tests, the workflow notebook's 24 cells,
requirements and CI. Preparation, patient splitting, detector/classifier training,
checkpoint resume, preprocessing, inference and artifact auditing were already modules.
Notebook-only operations were Colab secrets/Drive, runtime setup, reading training
histories, optional component validation and export. Component validation (cell 19)
now has a CLI; Drive/secrets/display/export remain orchestration. The archived
validation script had top-level ZIP extraction, pip installation, downloads and
model execution. Its original execution body is preserved inside `main`, making
imports safe. It remains historical, not the supported entry point.

Environment assumptions removed from supported execution: flat-only local imports,
manual PYTHONPATH, pip installation inside evaluation, Colab absolute paths and the
duplicate OpenCV providers. Supported validation uses the checked-out modules and
explicit artifact paths. It reads only val image/crop folders and cannot select test.
Its metric scope is detector plus annotated crops; it is not full-pipeline evaluation.

## Actual checks

- Before changes: existing suite **11 passed in 7.73s** on Python 3.11.17.
- `uv lock`: **Resolved 119 packages** (includes optional dependencies and CPU/GPU alternatives).
- `uv sync --locked`: successful in the working environment.
- Fresh environment `/tmp/ankh-uv-clean`: `uv sync --locked` installed **52 packages**, including
  CPU Torch 2.15.0+cpu, Torchvision 0.29.2+cpu and this project.
- Working environment after fixes: **14 passed in 12.89s**.
- Fresh locked environment after fixes: **14 passed in 12.84s**.
- AST comparison with base: **28 non-main functions/classes identical**; `common.py`,
  `cls_utils.py`, `losses.py` and `baseline.py` have identical complete ASTs. Archived
  evaluator body has identical AST statements after adding the import-safe guard.
- `uv lock --check`: success, **Resolved 119 packages in 2ms**.
- Clean-environment package imports (including archived evaluator), all five installed
  command help pages, all five module entry points and four legacy script help pages: success.
- `python -m compileall -q vision`: success; `git diff --check`: clean.
- `uv build`: successfully produced source distribution and wheel (ignored build outputs).
- Existing schema/threshold/preparation/split/resume/focal-loss tests remain intact.
  New tests cover config precedence/errors, package imports, and a complete synthetic
  validation command with fake models, checkpoint threshold 0.44, validation-only
  detector arguments, artifact hashes and refusal to overwrite evaluation output.
- No trained weights, data or prediction files added. No training or historical holdout run.

The first working-environment sync removed the old `opencv-python-headless` provider,
which also removed shared `cv2` files. A test failure revealed this collision. Repair:
`uv sync --locked --reinstall-package opencv-python`. Fresh installs did not need repair.
For an existing overlapping environment, use this repair or create a fresh `.venv`.
A synthetic test double also initially lacked `.eval()`; corrected to a minimal Torch
module. These failures were fixed before the passing results above.

## Preservation evidence and limits

No preprocessing, model architecture, inference thresholds, schema_version 1.0,
patient split rules, archived metrics or checkpoint hashes were changed. Inference
still uses historical generic defaults, distinct from the frozen final wrapper.
The migrated optional validation uses the notebook's fixed detector confidence and
checkpoint classifier threshold, not a new threshold search.

Saved checkpoints, prepared data, per-image probabilities and validation results live
in private Drive and were not available in this local checkout. Therefore no
saved-model inference or numerical comparison to their saved metrics was performed.
Synthetic regression and unchanged-function checks establish software preservation,
not clinical validation or saved-model numerical parity. The historical result numbers
in project documentation were left unchanged.

CPU execution is verified on Linux. CUDA 13.0 dependencies resolve to Torch 2.14.1 /
Torchvision 0.29.1 because the CUDA index lacks CPU's latest pair. CUDA installation,
GPU availability and model execution were not tested here. Windows is a lock target
and is included in CI; local Windows execution was not available. Do not infer a
GPU/Windows pass from Linux results. Additional Python versions and macOS are outside
the declared support matrix.

See [learning/setup guide](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/PYTHON_UV_GUIDE.md) for exact commands and exercise.
