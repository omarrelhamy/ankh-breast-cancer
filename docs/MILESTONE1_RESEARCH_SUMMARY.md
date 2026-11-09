# Milestone 1 research findings — 10 November 2026

## Research focus
Two separate modalities are required: imaging (2D mammograms) and genomics (VCF variants). Vision architecture is CLAHE → YOLOv8 lesion bounding boxes → EfficientNet-B4 benign/malignant classification. The research proposal described YOLOv8x, while reported experiments used YOLOv8s under GPU constraints.

## Dataset decision
| Domain | Chosen source | Evidence | Fundamental limitation |
| --- | --- | --- | --- |
| Imaging | CBIS-DDSM | Mammograms, lesion annotations and pathology labels | No matching patient VCF |
| Genomics | TCGA-BRCA | Tumor mutation research records | No verified same-person match to CBIS-DDSM mammograms; access/format dependent |

**Dual-dataset gap:** The selected sources do not create a paired mammogram–genome cohort. Combining them for demonstration is a synthetic software test, not clinical cross-validation, subtype confirmation, or a scientifically evaluated multimodal prediction.

## VCF access decision pending
TCGA/GDC open somatic mutation products often appear as MAF; raw VCF availability may be controlled. Before promising a VCF benchmark, inventory GDC file type, access class and annotation status. If access is unavailable, use explicitly labeled synthetic VCF fixtures and document their limitations.

## Acceptance and status
- **Research design:** completed.
- **Historical data preparation:** 3,103 mammograms, 3,567 lesion examples (reported; patient-level isolation audit outstanding).
- **Vision source:** training, inference and unit-test code present; four CI unit tests previously passed.
- **Later model scores:** YOLOv8s mAP@0.5 0.296 / recall 0.301; EfficientNet-B4 F1 0.727 / AUC 0.835, as **user-reported, not independently verified** training records.
- **Remaining:** finalize split leak audit; test methodology; checkpoint/run evidence; VCF parser; synthetic integration demo; final dashboard and report.
- **F1 > 0.85:** target, not achieved.
- **Segmentation and subtype confirmation:** requested in client spec, but not established by present box-detection/binary-classification model.

## Open questions for the supervisors
1. Is an explicitly simulated unpaired-genomics integration demonstration acceptable as an interim milestone?
2. Is a real-patient VCF necessary for the demo, or are synthetic fixtures allowed?
3. Are pixelwise segmentation and subtype verification separate required deliverables?
4. What evidence must accompany the next vision benchmark?

For the actual academic Word/PDF research submissions, use the separately prepared updated Sprint 1 computer vision report and Milestone 1 dual-dataset feasibility report. Large PDFs, training checkpoints, data and patient-related files are not stored in this source repository.
