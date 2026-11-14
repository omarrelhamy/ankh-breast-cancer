# ANKH — Deliverable register

**As of 14 November 2026.** Completion of an engineering task is not equivalent to formal supervisor approval.

| Work package | Deliverable | Status | Evidence |
| --- | --- | --- | --- |
| Sprint 1 D1 | Computer vision, CNNs and breast lesion detection research | Prepared; supervisor review to confirm | Original consolidated Sprint 1 DOCX/PDF report maintained separately |
| Sprint 1 D2 | Imaging/genomic dataset selection and feasibility | Prepared; genetic data linkage unresolved | Original consolidated report, [roadmap](ROADMAP.md) |
| Sprint 1 D3 | Sample YOLO/EfficientNet inference with annotated mammogram and structured output | **Evidence available** from subsequent trained pipeline; original pretrained-only test not reclassified as identical | [M3 final examples and JSON](M3_RESULTS_AND_EVIDENCE.md) |
| M2 imaging | Prepared cleaned CBIS-DDSM dataset, patient isolation, manifest, resized mask QA | **Engineering QA complete** | [Execution state](EXECUTION_STATE.md), [Drive artifacts](https://drive.google.com/drive/folders/1C3_0QRCaf-Ko4q_gne2PnN4_OyaK33PN) |
| M3 training | YOLOv8s and EfficientNet-B4 trained checkpoint evidence | **Complete** | Original Drive checkpoints, training logs and hashes in [execution state](EXECUTION_STATE.md) |
| M3 research | ResNet-50 comparative literature, training and validation comparison | **Complete** | [Research](M3_COMPARATIVE_RESEARCH.md), [ResNet report](https://drive.google.com/file/d/1ttwC0musI1yBX7ba9bTqFB8Ar_NjO_J_/view) |
| M3 evaluation | Frozen independent holdout test, inference outputs and figures | **Technical evaluation complete** | [Technical evidence index](M3_RESULTS_AND_EVIDENCE.md) |
| M3 submission | Final academic report and presentation with speaker notes | **Pending creation/review** | Link here once files are created and verified |
| M4 genomics | VCF/MAF interpretation, evidence integration and dashboard | **Not implemented** | Future scope in [roadmap](ROADMAP.md) |

## What is frozen

Original YOLOv8s + original EfficientNet-B4. Detector confidence 0.05; pipeline malignant threshold 0.36; separate annotated-crop threshold 0.44. The one authorized holdout evaluation is completed, and final test labels must not be used for further model selection.

## Artifact policy

Commit source code, tests, notebooks, small configuration/summary documents and links to verified files. Keep CBIS-DDSM image archives, VCF/MAF records, checkpoint binaries, full predictions and image exports in the controlled Drive project folder. Do not imply that a document has been uploaded to GitHub when it only exists separately in the file library or Drive.

Prior versions of `PROJECT_STATE.md` and earlier audit notes remain historical records; [current completion status](EXECUTION_STATE.md) supersedes their old “pending final test” statements. Do not rewrite historical experiment logs.
