# ANKH — Breast Cancer Imaging and Genomic Evidence Research

UPEI Cairo graduation project · Research prototype developed for Ankh Bio

**Team:** Omar Elhamy and Mohamed Rabie  
**University supervisor:** Dr. Hisham Hussein  
**Client representative:** Eng. Paula Kamel

ANKH investigates a two-stage mammography pipeline for locating suspicious lesions and estimating their benign/malignant classification. A separate genomic variant interpretation module and combined clinician-facing research dashboard are planned. **ANKH is not a clinically validated diagnostic or screening device.**

## Python and uv execution

See [the setup and learning guide](docs/PYTHON_UV_GUIDE.md) for locked installation, standard commands, TOML configuration, Windows and Colab guidance. From the repository root: `uv sync --locked`, then `uv run --locked pytest -q`. This does not require data or checkpoints. Historical training and holdout execution remain closed.

## Project status — 14 November 2026

| Academic milestone | Status |
| --- | --- |
| M1 — Literature review and dataset selection | Research report prepared; supervisor submission/acceptance to confirm |
| M2 — Imaging data preparation and quality assurance | Imaging engineering QA complete; genomic data access deferred |
| M3 — Imaging model development, comparative study and evaluation | **Technical evaluation complete**; academic report and presentation pending |
| M4 — Genomic variant interpretation and integration | Not implemented |

## Imaging architecture

```text
Original mammogram
  -> grayscale / CLAHE preprocessing
  -> YOLOv8s lesion bounding-box proposals
  -> padded candidate crops
  -> EfficientNet-B4 malignancy probabilities
  -> annotated mammogram + structured JSON
```

Selected models: **original YOLOv8s + original EfficientNet-B4**. An independently trained ResNet-50 comparator improved annotated-crop classification on validation data but did not provide a meaningful fixed-protocol full-pipeline improvement. The prior five-epoch YOLO fine-tuning trial was also rejected. Model and threshold choices were frozen before the one-time project holdout evaluation.

## Independent holdout results

Evaluation: 349 patients, 709 mammograms, 787 annotated lesions; patient-isolated project holdout.

| Component | Evaluation unit | Precision | Recall | F1 | ROC AUC |
| --- | --- | ---: | ---: | ---: | ---: |
| YOLOv8s detector | Lesions, confidence 0.05 / IoU 0.5 | 0.1354 | 0.4879 | 0.2120 | N/A |
| EfficientNet-B4 | 787 ground-truth lesion crops | 0.5835 | 0.8173 | 0.6809 | 0.8059 |
| Complete imaging pipeline | 709 mammograms | 0.5051 | 0.8311 | 0.6284 | 0.6966 |

Detector mAP@0.5: **0.2722**. The original 0.80/0.85 classifier F1 aspirations were **not met**. Detection recall is especially limited for calcifications; **27 malignant-labeled mammograms had no retained detection**. Negative predictions must not be interpreted as clinical reassurance. This is a project holdout, **not independent external-site clinical validation**.

See [Milestone 3 results and evidence](docs/M3_RESULTS_AND_EVIDENCE.md) for provenance, full comparisons and frozen configurations. Do not compare crop-level F1 with mammogram-level F1 as if they measure the same task.

## Source, research and deliverables

Start with the [repository handoff and artifact navigation](docs/README.md).

- [Repository checks and handoff verification](docs/VERIFICATION.md)
- [Milestone register and deliverables](docs/DELIVERABLES.md)
- [Milestone roadmap and pending decisions](docs/ROADMAP.md)
- [Milestone 3 final results and artifact index](docs/M3_RESULTS_AND_EVIDENCE.md)
- [Comparative literature review and evaluation protocol](docs/M3_COMPARATIVE_RESEARCH.md)
- [Verified execution state and hashes](docs/EXECUTION_STATE.md)
- [Data/Drive source reconciliation](docs/DRIVE_GITHUB_AUDIT_2026-11-09.md)
- [Vision implementation and tests](vision/README.md)
- [Colab workflow notebook](notebooks/Ankh_Vision_Workflow.ipynb)
- [Archived Colab execution notebook](https://colab.research.google.com/drive/1wkQMR3ukyVBwBauTpXqcqb8zSaFkQJh2)
- [Google Drive project root](https://drive.google.com/drive/folders/1C3_0QRCaf-Ko4q_gne2PnN4_OyaK33PN)

The repository contains source, notebooks, experiment records and document indexes. Large training data, saved checkpoints, evaluation images and prediction files remain in Drive, linked from the evidence index. The original Sprint 1 [research DOCX](docs/sprint-01/research_report.docx) and [report PDF](docs/sprint-01/sprint_report.pdf) are committed. They are historical research deliverables, distinct from the final M3 report, presentation and speaker notes, which remain pending.

## Reproducibility and boundaries

The prepared manifest was checked for patient isolation, model weights and frozen evaluator settings were hashed before holdout access, and the single final holdout run's saved metrics and artifact integrity were verified. **Do not rerun or retune using the final holdout to improve scores.** The selected models are frozen for this milestone.

CBIS-DDSM and the proposed TCGA-BRCA genomic data have no verified shared patient identifiers. Future integration must distinguish independent imaging/genomic evidence from patient-matched multimodal clinical validation. Segmentation requirements, genomic data format (VCF/MAF) and the formal F1 acceptance criterion remain questions for the supervisor/client.
