# Ankh Bio — Multimodal Breast Cancer Research Prototype

[![Source checks](https://github.com/omarrelhamy/ankh-breast-cancer/actions/workflows/checks.yml/badge.svg)](https://github.com/omarrelhamy/ankh-breast-cancer/actions/workflows/checks.yml)

UPEI Cairo graduation project — research decision-support prototype combining mammogram analysis and independently sourced genomic variant evidence. **Not a clinically validated diagnostic device.**

| Role | Name |
| --- | --- |
| Students | Omar Elhamy and Mohamed Rabie |
| Supervisor | Dr. Hisham Hussein |
| Client representative | Eng. Paula Kamel |

## Presentation guide (10 November 2026)
- [Sprint 1 deliverables ledger](docs/DELIVERABLES.md) — **one integrated academic research document for Tasks 1+2**, plus distinct practical model sample evidence (Task 3, pending verification).
- [Academic milestones and next sprint](docs/ROADMAP.md) — milestone names taken from the client meeting notes.
- [Project state and reported results](PROJECT_STATE.md) — honest distinction between GitHub-verified checks and historically reported model training.
- [Vision pipeline setup and CLAHE explanation](vision/README.md).

**Important:** The consolidated academic DOCX/PDF has been prepared separately for the meeting, but **is not yet committed as a binary artifact in GitHub**. The prior standalone genomic dataset-gap note is superseded as a submission structure.

## Architecture and verified implementation
```
2D mammogram → grayscale loading → CLAHE → YOLOv8 lesion boxes → lesion crops → EfficientNet-B4 benign/malignant score → structured JSON + annotated mammogram
                                  [planned] VCF/MAF variant parser → annotated genomic findings → transparent research combiner → dashboard and report
```
**CLAHE is actually present in source code**, not just proposed: `vision/common.py` implements OpenCV Contrast Limited Adaptive Histogram Equalization with clip limit 2.0 and tile grid 8×8; `vision/prepare_data.py` uses it when exporting images, and `vision/pipeline.py` uses it during inference. We have not measured whether using CLAHE is better than omitting it.

Original research proposed YOLOv8x; later reported detector runs used YOLOv8s due to GPU constraints. Do not attribute one model variant's metrics to the other.

## Data challenge
CBIS-DDSM supplies annotated mammograms. TCGA-BRCA is being investigated for genomic mutation records. **No verified patient-by-patient linkage exists across our chosen datasets.** Synthetic linkage only tests software communication; it cannot establish medical subtype verification. Open GDC mutation products may be MAF rather than accessible VCF; verify access before promising the genomic module.

## Verification status
- GitHub repository contains preparation, training and inference scripts and previously passed **four CI unit tests**.
- Later classifier F1 **0.727** / AUC **0.835**, YOLO mAP@0.5 **0.296** / recall **0.301** are **historical reported scores, not independently reconciled with training logs and saved weights here**.
- Major open work: patient overlap / mask audits, checkpoint and run provenance, actual sample imaging outputs, genomic parser, integration, dashboard.
- Scripts currently on `main` automatically evaluate test data. [Draft PR #8](https://github.com/omarrelhamy/ankh-breast-cancer/pull/8) proposes safer opt-in evaluation and explicit best-detector loading, **but is not tested or merged**.

## Run locally
Python 3.11. From `vision/`:
```bash
python -m pip install -r requirements.txt
python -m pytest -q tests
```
See [vision documentation](vision/README.md) for data preparation, training and inference commands. Keep datasets, private patient files and trained weights out of this repository; store artifact hashes and access-controlled storage locations in run records.

## Directory responsibilities
| Folder | Role |
| --- | --- |
| `vision/` | Preprocessing, detectors, classifiers, inference and tests |
| `docs/` | Sprint research, deliverable tracking and academic roadmap |
| `experiments/` | Reproducibility and run records |
| `results/` | Small, safe demonstration results when verified |
| `genomics/`, `combiner/`, `dashboard/` | Planned modules; no finished implementation established |

Project code / third-party data retain their respective licensing constraints. Ultralytics licensing requires review before distribution.
