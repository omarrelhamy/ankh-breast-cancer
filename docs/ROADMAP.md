# ANKH academic milestone roadmap

Status recorded on 14 November 2026. Academic acceptance remains subject to supervisor/client review.

| Milestone | Completed evidence | Remaining work |
| --- | --- | --- |
| **M1 — Literature review and learning** | Sprint 1 [DOCX](sprint-01/research_report.docx) / [PDF](sprint-01/sprint_report.pdf) covering computer vision, CNNs, model rationale, CBIS-DDSM and TCGA-BRCA dataset research | Confirm report submission/review; retain original report without retroactively changing historical claims |
| **M2 — Data collection and preparation** | Prepared 3,103 mammograms / 3,567 lesions; corrected patient-isolated manifest; 80 resized-mask cases screened and engineering QA recorded | Select and verify accessible genomic variant records when M4 begins; clinician-level annotation acceptance not claimed |
| **M3 — Model development and evaluation** | YOLOv8s and EfficientNet-B4 checkpoints; rejected detector fine-tuning trial; trained ResNet-50 comparator; real inference; one frozen independent holdout test; charts/predictions and reproducible record | Compile final academic report, presentation and defense notes; obtain review/acceptance |
| **M4 — Genomic interpretation and implementation** | Scope and limitations identified | Confirm VCF versus MAF, accessible variant data, biological interpretation rules, integration semantics and dashboard; implementation not begun |

## Imaging milestone closure

Selected architecture: **original YOLOv8s + original EfficientNet-B4**, selected from validation evidence. Final holdout: **349 patients, 709 mammograms, 787 lesion crops**. Detector mAP@0.5 **0.2722**, classifier F1 **0.6809**, mammogram-level pipeline F1 **0.6284**. The 0.80/0.85 aspirations were not achieved. The final holdout is locked; no further tuning on these test labels.

Navigation: [handoff index](README.md). Full details: [Milestone 3 evidence](M3_RESULTS_AND_EVIDENCE.md) and [frozen execution state](EXECUTION_STATE.md).

## Submission sequence

1. Prepare a coherent M3 technical report grounded in frozen validation/holdout evidence, with the comparative literature review and genuine failure analysis.
2. Create a presentation and concise defense notes consistent with the report; use saved original figures and annotated examples.
3. Supervisor/client review of milestone outcomes, F1 acceptance target and any segmentation expectations.
4. Start M4 only after identifying lawful accessible genomic datasets and defining what the combined display can, and cannot, prove.

## Decisions requiring supervisor/client input

- Is the F1 >0.85 statement a strict acceptance threshold? If so, for which component and evaluation unit?
- Is lesion bounding-box localization sufficient, or is **pixel-wise segmentation** required?
- What qualifies as genetic “verification” when imaging (CBIS-DDSM) and genomic (TCGA-BRCA) sources have no established matched patients?
- Is VCF required, or may authenticated public MAF data and explicitly labeled fixtures be used for an initial interpretation demonstration?

The dashboard is planned, not delivered. Genetic risk variants are not diagnostic proof of an existing malignancy.
