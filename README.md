# Ankh — Breast Cancer Detection and Genomic Validation

UPEI Cairo graduation project, developed for Ankh Bio.

**Team:** Omar Elhamy and Mohamed Rabie  
**Supervisor:** Dr. Hisham Hussein  
**Client:** Eng. Paula Kamel

We're developing a research prototype that finds suspicious areas in mammograms and classifies lesion crops as benign or malignant. A genomic variant reader, combined report, and dashboard are planned. This is **not a clinically validated diagnostic system**.

## Imaging workflow

```text
CBIS-DDSM mammogram
   -> CLAHE contrast enhancement
   -> YOLOv8s: locate possible lesions (bounding boxes)
   -> padded lesion crops
   -> EfficientNet-B4: benign / malignant probability
   -> JSON and annotated image
```

We chose CBIS-DDSM for imaging and are investigating TCGA-BRCA for genomic variant data. These datasets have no verified patient-to-patient link, so synthetic fusion examples cannot constitute medical verification.

## What is actually complete?

- Research into CNNs, mammography, detection, classification, and candidate datasets; combined research document prepared separately.
- CBIS-DDSM preparation and audit: 3,103 images / 3,567 lesion examples. The saved Colab code resolved 31 overlapping original patient IDs using a test-priority policy and verified patient isolation in the cleaned manifest.
- Preliminary YOLOv8s detector training: 50 epochs, checkpoint saved. Final-epoch validation mAP@0.5 **0.30094** and recall **0.29630**.
- Preliminary EfficientNet-B4 classifier training: best validation F1 **0.72679**, AUC **0.83502** at epoch 9; early stopping at epoch 17.
- Model checkpoints and training logs preserved on Google Drive; saved Colab output verifies both model reloads and nine unit tests.
- Final standalone test and end-to-end imaging performance **not yet established**. Genetic module and dashboard **not built**.

These are **validation and training-run results**, not independent clinical performance claims.

## Run the workflow

Open [Ankh Vision Workflow](notebooks/Ankh_Vision_Workflow.ipynb) in Colab. It checks out this private repository,
mounts the original Drive paths, audits the saved prepared data, and verifies the saved checkpoints before
loading the models. Training is disabled by default. New experiments and exports use a separate Drive directory.

The [Drive and GitHub audit](docs/DRIVE_GITHUB_AUDIT_2026-11-09.md) records the historical notebook and
archive used to train the existing models.

## Where things live

- [Sprint 1 deliverables](docs/DELIVERABLES.md)
- [Academic roadmap](docs/ROADMAP.md)
- [Project state and results](PROJECT_STATE.md)
- [Vision script usage](vision/README.md)
- [Google Drive project root](https://drive.google.com/drive/folders/1C3_0QRCaf-Ko4q_gne2PnN4_OyaK33PN) — notebooks, prepared data archive, audit results, logs, model checkpoints, export ZIP
- [Original training notebook](https://colab.research.google.com/drive/1kUMBVHVUwW7908sYSQFzPERFxhz4u928)

The repository stores code, documents and tests. Full datasets and trained checkpoint files are retained externally in Drive. Earlier GitHub CI passed four unit tests; the newer Colab code passed nine.

## Next

Run the mounted data audit and a raw validation image in Colab. Review the resized masks, freeze the evaluation protocol using validation, then assess the holdout once. Genomics integration follows imaging verification.
