# Repository handoff verification — 14 November 2026

## Scope and provenance

The inspected main commit was `c88280be0c7335eee617d158e1f670037d13a062`. All 44 tracked files were retrieved through GitHub; text and Sprint 1 DOCX/PDF bytes matched their Git blob hashes. The changes in this handoff preserve medical data, model weights, frozen thresholds and all existing experiment artifacts.

PR [#9](https://github.com/omarrelhamy/ankh-breast-cancer/pull/9) was already merged on 14 November. Its head `688b9d3a95f1f24d879cae70a12e651e34e72eb3` is an ancestor of main. The verification branch at `69fc285890b9e05a9f12e993aca0109ed4276192` had no unique commits and was five commits behind inspected main. No duplicate merge or branch deletion was needed.

## Checks executed on the handoff snapshot

| Check | Result |
| --- | --- |
| `python -m pytest -q vision/tests` | **11 passed**; one environment-plugin deprecation warning |
| `python -m compileall -q vision` | Passed |
| Imports | Nine import-safe vision modules loaded without models or medical data |
| CLI parsing | `--help` passed for preparation, QA, inference and both trainers; no training invoked |
| Notebook syntax | All 12 code cells compiled after IPython syntax transformation; no cells executed |
| Dependency consistency | `pip check`: no broken requirements; declared versions satisfy installed versions |
| Repository links | All relative Markdown targets resolved, including the two existing Sprint 1 binary reports |
| Drive evidence navigation | Linked folders/files found through the connected account; access by other recipients was not changed or established |
| Diff hygiene | No whitespace errors, medical data or checkpoint additions |

Observed local environment: Python 3.12.14, torch 2.15.0+cpu, torchvision 0.29.2+cpu, ultralytics 8.4.203, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, OpenCV headless 5.0.0.93, Pillow 13.0.0, tqdm 4.70.1, pytest 9.2.0, matplotlib 3.10.8 and kagglehub 1.0.3. CI targets Python 3.11; its final-commit run is separate from these local checks.

`evaluate_validation_baseline.py` is an archived executable evaluation script with top-level file/model operations. It was syntax-checked and its dependencies checked; it was deliberately not imported or executed. The tests exercise synthetic fixtures, including a tiny CPU resume test, not training on medical data or the saved models. The external pytest warning concerns anyio's deprecated CallSpec2 import, not a failed project test.

The archived evaluator directly imports matplotlib and kagglehub; both are now declared in requirements. CI installs that manifest and checks the nine safe imports. No inference thresholds or algorithmic source code changed. The generic inference CLI is documented separately from the executed frozen final wrapper.

Bibliography link retrieval was partial: PMLR, arXiv and an existing PMC full-text source were readable; publisher redirects, a browser check and a PDF access restriction prevented complete live verification. Canonical identifiers and the existing citations were retained. No new literature review or model-performance claim was added.

The [handoff index](README.md) distinguishes completed technical records from pending academic report, presentation and speaker notes. This source verification does not rerun QA, training or the final holdout and does not establish clinical validity.

## Historical setup verification

The original setup record below is retained as dated evidence. Its test count and pending GPU status describe 6 November, not current M3 completion.

# Setup verification — 6 November 2026

- Source commit: `957a1dabe3fe66cbaf1c7d9562991f74cf92ba69`
- [GitHub Actions run](https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/42236194433): completed successfully.
- `python -m compileall -q vision`: passed.
- `python -m pytest -q vision/tests`: **4 passed in 2.40s**.
- Environment observed in run logs: Python 3.11.18; torch 2.15.0+cpu; torchvision 0.29.2+cpu; numpy 2.4.6; pandas 3.1.1; opencv-python-headless 5.0.0.93; Pillow 13.0.0; pytest 9.2.0.

These tests exercise synthetic data conversion, crop padding and focal loss. They do not establish real-data annotation quality, patient separation in the actual dataset, detector/classifier performance, checkpoint resume behavior or clinical validity. GPU training dependencies and a full training environment remain to be validated.
