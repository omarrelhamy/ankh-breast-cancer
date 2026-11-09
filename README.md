# Ankh — Breast Cancer Detection and Genomic Validation

Graduation project at UPEI Cairo, developed for Ankh Bio.

**Team:** Omar Elhamy and Mohamed Rabie  
**Supervisor:** Dr. Hisham Hussein  
**Client:** Eng. Paula Kamel

We're building a system that analyzes mammograms and, later, checks relevant genetic variants alongside the image findings. The imaging part is under development. The genetic integration and web app are not built yet.

## How it works

```text
Mammogram
   |
   v
CLAHE (contrast enhancement)
   |
   v
YOLOv8 (find possible lesions)
   |
   v
EfficientNet-B4 (classify each cropped lesion)
   |
   v
Prediction JSON and annotated image

Planned: VCF/MAF reader -> mutation findings -> combined report -> dashboard
```

We use CLAHE when preparing the training images and in the prediction pipeline. It's an OpenCV contrast-enhancement method; the settings and code are in [vision/common.py](vision/common.py).

Our initial research proposed YOLOv8x. We used the smaller YOLOv8s in the reported experiments because of GPU limits.

## Current progress

- Computer vision research and dataset-selection report prepared for Sprint 1.
- CBIS-DDSM mammograms processed for detection and classification in the earlier project work.
- YOLOv8s and EfficientNet-B4 training runs reported; results still need checking against saved logs and weights.
- Four unit tests passed in an earlier [GitHub Actions run](https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/42236194433).
- We still need verified sample predictions and a clean evaluation before calling the vision baseline complete.

The chosen image and genomic datasets (CBIS-DDSM and TCGA-BRCA) do not have a verified patient-level link. For now, any combined example would be a software demonstration with simulated pairing, not clinical genetic confirmation.

## Documents

- [Sprint 1 tasks and deliverables](docs/DELIVERABLES.md)
- [Milestones and next steps](docs/ROADMAP.md)
- [Latest project notes](PROJECT_STATE.md)
- [How to run the vision code](vision/README.md)

The consolidated Sprint 1 research report is prepared separately as a Word/PDF file. The final binary version has not yet been added here.

## Running the code

Use Python 3.11. From the `vision/` folder:

```bash
python -m pip install -r requirements.txt
python -m pytest -q tests
```

See [vision/README.md](vision/README.md) for dataset preparation, training and inference commands. GPU training was done separately in Colab, not GitHub Actions.

## Repository folders

| Folder | Purpose |
| --- | --- |
| `vision/` | Data preparation, model training, inference and tests |
| `docs/` | Sprint reports, deliverables and project roadmap |
| `experiments/` | Training run records |
| `results/` | Small demonstration outputs |
| `genomics/`, `combiner/`, `dashboard/` | Planned parts of the application |

We don't store datasets, patient files, credentials or large model checkpoints in GitHub.

**Note:** This is a university research project, not a validated medical device. Before final model evaluation, we need to check the train/test patient split. The training scripts on `main` also still evaluate the test split automatically; [PR #8](https://github.com/omarrelhamy/ankh-breast-cancer/pull/8) contains a proposed fix awaiting testing.
