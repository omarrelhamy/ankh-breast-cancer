# Ankh Bio — Multimodal Breast Cancer Research Prototype

[![Source checks](https://github.com/omarrelhamy/ankh-breast-cancer/actions/workflows/checks.yml/badge.svg)](https://github.com/omarrelhamy/ankh-breast-cancer/actions/workflows/checks.yml)

UPEI Cairo graduation project developing a research **decision-support prototype** combining mammography lesion analysis with independently sourced genomic variant evidence. **Not clinically validated and not intended for diagnosis.**

| Role | Name |
| --- | --- |
| Student team | Omar Elhamy and Mohamed Rabie |
| University supervisor | Dr. Hisham Hussein |
| Client representative | Eng. Paula Kamel |

## Status as of November 9, 2026

**Research and source code:** Sprint 1 computer-vision research and the source pipeline are available; CI has passed four unit tests. **Reported training:** later YOLOv8s and EfficientNet-B4 training results exist in project discussions but are not yet independently corroborated by complete training artifacts in GitHub. **Not complete:** patient-isolated final evaluation, genomic reader, combiner, dashboard and integrated report.

Consult [PROJECT_STATE.md](PROJECT_STATE.md) for exact reported metrics, provenance and limitations; [deliverables](docs/DELIVERABLES.md) for milestone status; [roadmap](docs/ROADMAP.md) for development plans.

## Architecture

`Mammogram → CLAHE → YOLOv8 lesion detection → lesion crops → EfficientNet-B4 benign/malignant classification → JSON`

**Planned parallel branch:** `VCF / mutation data → variant parsing and evidence annotations → rule-based research synthesis → dashboard/report`

The proposal named YOLOv8x; later reported runs used **YOLOv8s** due to resource constraints. These are different capacity variants of the YOLOv8 family.

## The dual-dataset gap

Imaging research uses **CBIS-DDSM** and genomic research investigates **TCGA-BRCA**. These are different patient cohorts with **no verified same-patient mammogram↔VCF linkage**. The two streams can be validated separately and combined in a transparent software demonstration, but such a simulation cannot establish a medically validated joint model or confirm a patient's cancer subtype. TCGA/GDC open mutation datasets are commonly distributed in MAF while access to raw VCF may be controlled: data access is an unresolved work item, not a completed acquisition.

## Local development

Python 3.11. Install `python -m pip install -r vision/requirements.txt` and run `python -m pytest -q vision/tests`. For GPU training use the separate documented Colab environment. See [vision README](vision/README.md).

**Known evaluation issues requiring correction before final metrics:** global patient overlap risk across source CSVs; training scripts currently run test-set evaluation automatically; detector validation should explicitly select the saved best checkpoint. Do not use existing scripts' test outputs as independent final hold-out metrics without an audit.

## Folder guide

| Folder | Contents |
| --- | --- |
| vision/ | Preprocessing, training scripts, inference and tests |
| docs/ | Research drafts, milestone tracking, methodology, roadmap |
| experiments/ | Run records and reproducibility templates |
| results/ | Small, non-sensitive demo artifacts |
| genomics/, combiner/, dashboard/ | Planned modules; implementation not yet established |

Do not commit images, patient data, private VCF/MAF, model weights, secrets or large datasets. Record external artifact storage URLs and hashes. Ultralytics licensing requires review before distribution. No open-source license has yet been assigned pending team/client agreement.
