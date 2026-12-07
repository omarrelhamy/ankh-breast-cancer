# Milestone 3 — Final imaging results and evidence

**Technical evaluation closed:** 14 November 2026  
**Verified execution state:** [69fc285](https://github.com/omarrelhamy/ankh-breast-cancer/commit/69fc285890b9e05a9f12e993aca0109ed4276192)  
**Purpose:** Reproducible university research prototype, not a validated clinical diagnosis/screening system.

## Experimental progression

1. Prepare a patient-isolated CBIS-DDSM imaging dataset and complete engineering quality checks.
2. Train YOLOv8s lesion detector (50 historical epochs) and EfficientNet-B4 benign/malignant classifier (historical early stopping at epoch 17; best epoch 9).
3. Validate genuine mammogram → detected boxes → crop classification → JSON and annotated-image outputs.
4. Test one five-epoch YOLOv8s fine-tuning candidate: performance worsened; original detector retained.
5. Train one ImageNet-pretrained ResNet-50 classifier comparator on the existing 2,375 training crops and evaluate it on the same 405 validation crops as EfficientNet-B4: improved crop F1 but not meaningfully the fixed-protocol full pipeline; EfficientNet-B4 retained under the recorded selection rule.
6. Freeze original checkpoint hashes, preprocessing, thresholds and evaluator before the single independent project holdout test. No test-label tuning or second holdout run.

## Comparative validation results

| Evaluation / model | F1 | AUC | Interpretation |
| --- | ---: | ---: | --- |
| EfficientNet-B4, 405 annotated lesion crops | 0.7268 | 0.8350 | Original classifier |
| ResNet-50, same 405 lesion crops | 0.7547 | 0.8573 | Better observed crop metrics, not proven generalizable superiority |
| Original YOLO + EfficientNet, matched cached-proposal pipeline (355 mammograms) | 0.6302 | 0.7057 | Fair comparator protocol |
| Original YOLO + ResNet, same cached-proposal pipeline | 0.6313 | 0.6923 | Insufficient practical improvement |
| Original calibrated pipeline, separate historical full-resolution protocol | 0.6449 | 0.7085 | Do not substitute into cached-box comparison |

Both classifier thresholds were selected on validation. ResNet and EfficientNet historical epoch budgets differed; this was not a purely architecture-only causal study. The paired patient-bootstrap interval for crop F1 improvement included zero.

## Final independent holdout — selected original pipeline only

349 patients, 709 mammograms and 787 annotated lesions. Patient/image split isolation verified before evaluation. The holdout was evaluated once with frozen settings.

| Component | Evaluation unit | Precision | Recall | F1 | ROC AUC | Accuracy |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Detector | 787 lesions; conf 0.05, IoU 0.5 | 0.1354 | 0.4879 | 0.2120 | N/A | N/A |
| Classifier | 787 annotated lesion crops; threshold 0.44 | 0.5835 | 0.8173 | 0.6809 | 0.8059 | 0.6963 |
| Full pipeline | 709 mammograms; malignant threshold 0.36 | 0.5051 | 0.8311 | 0.6284 | 0.6966 | 0.5896 |

Detector mAP@0.5 **0.2722**; mAP@0.5:0.95 **0.1131**. Detector confusion at fixed confidence and IoU: TP384, FP2451, FN403. Classifier TN293/FP182/FN57/TP255. Pipeline TN172/FP241/FN50/TP246.

At the fixed detector operating point, calcification recall was **113/382 = 29.58%** versus mass recall **271/405 = 66.91%**. 108 mammograms had no retained boxes, including 27 malignant-labeled mammograms. Many unmatched boxes and false-positive image predictions remain; annotations may be incomplete and mismatch alone does not prove a box is healthy tissue.

The classifier F1 declined from 0.7268 validation to 0.6809 holdout. The calibrated full pipeline F1 declined from 0.6449 validation to 0.6284 holdout. These refer to different samples and are not evidence of clinical generalization. The aspirational 0.80/0.85 F1 targets were not met.

## Frozen evaluation record

Original detector/checkpoint SHA256: `108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5`.  
Original classifier/checkpoint SHA256: `7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa`.  
Config SHA256: `cc07701c7fdaa9e4b48646f26247c8ca5800e9d472f83f2585b90808988bcd01`.  
Manifest SHA256: `c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925`.

The evaluation produced **709 JSON predictions, 787 crop predictions, 12 annotated examples**, ROC/PR and confusion plots, and **1,472 verified artifact digests**. A reproducible record is saved, but cryptographic file hashing is not medical or clinical validation.

## Evidence links

The [handoff artifact index](../../README.md) includes direct links to M2 QA, both rejected/archived experiments, the executed frozen evaluator, figures and original checkpoints.

- [Complete technical closure folder](https://drive.google.com/drive/folders/1M22wmbsnLWFoZ4YGO-7cAEjMIwyki4-C)
- [Final technical results](https://drive.google.com/file/d/1RMUtc6JLcYfwT6tepJkKZpKEbz4I4dnk/view)
- [Frozen evaluation configuration](https://drive.google.com/file/d/1iFqlHtrgjD2xf3jTNpr6LNf9dC050S8R/view)
- [Machine-readable final results](https://drive.google.com/file/d/1_hR8NGw6Uwr_mYbcYxRh3iSolI5rHs3T/view)
- [Holdout annotated examples](https://drive.google.com/drive/folders/1fNn2dZketpBLkNtO7Mf2rt4YYz2XCMfp)
- [Comparative classifier research and full report](https://drive.google.com/file/d/1ttwC0musI1yBX7ba9bTqFB8Ar_NjO_J_/view)
- [Comparative training artifacts](https://drive.google.com/drive/folders/1fJlBr7yCW6xC4yNnZDVxzYHy5lqO104p)
- [Execution state and provenance](M3_HOLDOUT_EXECUTION_RECORD.md)
- [Literature and protocol](../research/M3_COMPARATIVE_RESEARCH.md)

## Limitations and scope

This evaluation is a cleaned **project holdout**, not independent external clinical-site validation. The mammograms come from retrospective lesion-enriched data, and multiple images per patient introduce correlated outcomes. Original partitions required patient-overlap correction. Neither model supports patient-level diagnostic reassurance, autonomous clinical triage or a reliable “no lesion” decision.

The genetic interpretation and dashboard are a **separate next milestone**. There is no established patient linkage between CBIS-DDSM images and proposed TCGA-BRCA mutations. Genomic variants may convey susceptibility or tumor biology, not necessarily current cancer in the person represented by an unrelated mammogram.

**Academic deliverables still to prepare:** consolidated Milestone 3 report, presentation, defense notes, and supervisor/client acceptance. Keep this evidence record unchanged when preparing them.
