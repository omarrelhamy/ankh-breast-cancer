# Ankh Breast Cancer Decision Support

[![Source checks](https://github.com/omarrelhamy/ankh-breast-cancer/actions/workflows/checks.yml/badge.svg)](https://github.com/omarrelhamy/ankh-breast-cancer/actions/workflows/checks.yml)

University graduation project for Ankh Bio: mammogram lesion detection and classification, with a planned genomic evidence stream and unified report.

| Role | Name |
| --- | --- |
| Student team | Omar Elhamy · Mohamed Rabie |
| University | University of Prince Edward Island (UPEI), Cairo |
| University supervisor | Dr. Hisham Hussein |
| Client representative | Eng. Paula Kamel |

## Current status

Existing vision code imported for audit. Research report available. Full training and end-to-end performance are not yet verified in this restart. Genomics, combiner and dashboard are planned. See [project state](PROJECT_STATE.md), [deliverables](docs/DELIVERABLES.md), and [roadmap](docs/ROADMAP.md).

## Architecture

Mammogram → CLAHE contrast enhancement → YOLOv8 lesion boxes → EfficientNet-B4 lesion classification → structured JSON.

Planned: annotated genomic variants → rule-based evidence combiner → LLM-assisted report → web dashboard.

Vision and genomic datasets are unpaired. Simulated joint profiles can test integration, but cannot establish clinical validity or subtype confirmation. Research decision support only.

## Repository guide

| Folder | Contents |
| --- | --- |
| vision/ | Existing preprocessing, training, inference and tests |
| docs/ | Reports, evidence index, decisions and workflow |
| experiments/ | Run ledger and reproducibility template |
| results/ | Small shareable metrics and demo outputs; no patient data |
| genomics/, combiner/, dashboard/ | Planned modules, not implemented |

## Run locally

Use Python 3.11 in a virtual environment. Install with `python -m pip install -r vision/requirements.txt`. Run `python -m pytest -q vision/tests`. See [vision instructions](vision/README.md) for existing commands. Full training requires the dataset and suitable GPU; use Colab.

**Before new training:** resolve patient overlap across source splits, inspect masks/crops, separate final test evaluation from tuning, and add classifier resume support. Existing scripts evaluate test data automatically; they must be revised before the new experiment series.

## Evidence and reproducibility

Every experiment records its code commit, split manifest hash, environment, seed, settings, validation metrics and artifact location. Select models on validation data; reserve final test assessment. The 85% F1 figure is a target, not an achieved result. Historical smoke-test figures are reported in project state with their evidence limitations.

## Data and rights

Do not commit datasets, weights, credentials or identifiable patient information. Keep large artifacts externally and record their links and hashes. Third-party data and dependencies retain their own terms; Ultralytics licensing must be reviewed before distribution or commercial deployment. No open-source license is assigned to this project pending team/client agreement.
