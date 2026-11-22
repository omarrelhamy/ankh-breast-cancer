# ANKH — Supervisor meeting handoff (22 November 2026)

**Purpose:** Accurate presentation of completed experiments, unresolved execution blockers, and next steps following Eng. Paula's feedback. This is a navigation/meeting document, not an amendment to frozen research results.

## Current scientific status

- **Selected baseline:** original YOLOv8s detector + EfficientNet-B4 lesion classifier, based on development comparisons. Original imaging holdout was evaluated once with frozen settings on 14 November; do not rerun it or retune based on holdout labels.
- **Development annotated-crop classifier (405 lesions):** EfficientNet-B4 F1 **0.726790**, AUC **0.835019**; independently trained ResNet-50 F1 **0.754717**, AUC **0.857297**. The observed F1 increase is **0.027927** (2.79 percentage points), but the paired patient-bootstrap uncertainty interval included zero.
- **Matched cached-proposal pipeline validation (different protocol from the full-resolution calibrated record):** original YOLO + EfficientNet F1 **0.630208**; original YOLO + ResNet F1 **0.631300**. The observed improvement of **0.001092** did not support replacing EfficientNet. ResNet was never tested on the final holdout.
- **Five-epoch YOLO fine-tuning:** native detector mAP@0.5 **0.295645 → 0.294575**; historical calibrated full pipeline F1 **0.644860 → 0.600000**. Original YOLO retained.
- **Frozen independent project holdout:** 349 patients, 709 mammograms, 787 lesion annotations. Original EfficientNet on annotated crops F1 **0.680908**; original full imaging pipeline mammogram-level F1 **0.628352**, recall **0.831081**; original detector mAP@0.5 **0.272214**. These are not clinical validation results.
- **Failure analysis:** Calcification localization is weak, and unmatched detections/false positives limit the full pipeline. A higher ROI classifier F1 does not imply a higher end-to-end F1.
- **Paula's approximate F1 0.89 comparator:** exact publication and evaluation protocol have not been identified; do not claim its reported result is directly comparable to our data or evaluation unit.

See [frozen evidence](M3_RESULTS_AND_EVIDENCE.md), [execution provenance](EXECUTION_STATE.md), [comparative research](M3_COMPARATIVE_RESEARCH.md), and [deliverable register](DELIVERABLES.md).

## Repository status at meeting preparation

| PR | State | Scope | Decision |
| --- | --- | --- | --- |
| [#9](https://github.com/omarrelhamy/ankh-breast-cancer/pull/9) | Merged | Audited Colab / training safeguards | Historical, do not redo |
| [#10](https://github.com/omarrelhamy/ankh-breast-cancer/pull/10) | Open, targets main | Python 3.11, uv, script packaging, test/CI setup | Review independently first |
| [#11](https://github.com/omarrelhamy/ankh-breast-cancer/pull/11) | Open, stacked on #10 | Paired tiled-inference protocol | No real GPU result yet |
| [#12](https://github.com/omarrelhamy/ankh-breast-cancer/pull/12) | Draft, stacked on #11 | Canonicalize seven same-patient duplicate mammogram aliases: 355 → 348 unique images; preserve 405 lesion rows and 183 patients | Review amendment and real-pixel preflight |
| [#13](https://github.com/omarrelhamy/ankh-breast-cancer/pull/13) | Draft, stacked on #12 | Single EfficientNet-B4 AdamW weight-decay candidate 1e-4 → 1e-3 | Prepared, not trained |

At inspection on 22 November, the GitHub Actions **Source checks** workflow had succeeded for the four branch heads. Those checks do not establish real-data parity or GPU experiment success. Previously recorded Colab access was blocked by a proxy HTTP 403; hardware, data and checkpoint preflight remain unresolved. Do not merge stacked experimental PRs merely because synthetic CI passed.

## Next engineering priorities

1. **Review #10** for a safe reproducible base, including source checks, paths/Drive compatibility, and explicit human merge approval. No need to merge the experimental stack for the meeting.
2. **Recover a legitimate GPU execution environment** and stage original *development-only* train/validation inputs and hashes. Do not access the frozen final test again.
3. **Complete the corrected cohort preflight** for the proposed paired full-image vs tiled inference; keep thresholds, weights and annotations fixed. Only then execute and report genuine validation outputs under the preregistered guardrails.
4. **Perform B4 regularization experiment only with verified data/checkpoint preflight**, fixed comparator protocol, and retained historical baseline; do not claim improvement before execution.
5. **Prepare M3 academic report/slides** grounded in saved annotated examples, actual training and error-analysis figures. Supervisor/client acceptance has not been recorded.

## Genomics — data research and plan only, no implementation yet

Candidate source: TCGA-BRCA genomic variants. Establish whether lawfully accessible files are **VCF or MAF** (they are not interchangeable); inspect licensing/access and sample-level label metadata. Identify a small, nonidentifying research demonstration cohort, subject to Paula's clarification about what “five benign and five malignant” means: clinical lesion diagnosis is not equivalent to benign/pathogenic variant classification. Build a provenance table with data source, format, sample identifier, variant consequence, annotation source, label definition and caveats. Do not invent matching patient identities between CBIS-DDSM and TCGA-BRCA. With unpaired records, a later demo shows software integration and **two independent evidence streams**, not genetic confirmation of the mammogram's patient's cancer.

## Ask Dr. Hisham / Eng. Paula

1. Which exact **F1 definition and evaluation unit** (annotated lesion crop vs full mammogram) does the desired target refer to? Can Paula share the publication/DOI and protocol for F1 ~0.89?
2. Is the original engineering baseline accepted as M3 research evidence while performance improvement experiments continue?
3. Does bounding-box localization meet current requirements, or is pixel segmentation required?
4. Is the genomic milestone initially *dataset discovery and methodology*, with implementation deferred? What dataset access and label semantics qualify for the intended demonstration?
5. What is the date and submission format for the consolidated M3 paper and presentation?

**Meeting claim to avoid:** “We achieved 0.89 / completed VCF / improved full pipeline substantially.” Neither is supported by the available evidence.
