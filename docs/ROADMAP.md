# Ankh academic milestones and engineering plan

The client meeting brief defines four milestones. Engineering work overlaps them; the milestones are not the same as our sprint numbering.

| Academic milestone | Current evidence | Remaining acceptance work |
| --- | --- | --- |
| **1 — Literature review and learning** | CV research, CNNs, model and dataset selection documented; completed officially | Keep consolidated report available for review |
| **2 — Data collection and preparation** | CBIS-DDSM processed; source patient-overlap audit and corrected patient-isolated manifest saved; 3,103 images and 3,567 lesions | Review masks and exact final manifest; confirm accessible TCGA-BRCA genomic records and formats |
| **3 — Model development and evaluation** | YOLOv8s + EfficientNet-B4 preliminary models trained; logs, weights, metrics and saved Colab reload tests | Reconcile code versions, demonstrate real inference, final holdout evaluation, error analysis, performance improvements |
| **4 — Genetic verification and implementation** | Proposed data sources and integration design | Define variant interpretation scope, implement parser/combiner/dashboard, test and document limitations |

## Next work in order

1. **GitHub synchronization:** Compare the archived Drive `vision_pipeline_restart.zip` with `main`, review the patient-split and evaluation fixes, test them and merge the right source. Do not blindly overwrite the working pipeline.
2. **Dataset quality:** Inspect the 80 resized-mask cases, confirm manifest hashes and final patient isolation.
3. **Imaging demo:** With actual stored `best.pt` files, produce original mammogram → detector boxes → classifier outputs → JSON + annotated image.
4. **Evaluation:** Tune the detector operating threshold on validation, freeze settings and evaluate the held-out test **once**. Report detector and classifier metrics separately from end-to-end metrics. Analyze misses.
5. **Model improvement:** Compare modifications under a reproducible protocol rather than increasing epochs blindly.
6. **Genomics:** Confirm accessible TCGA-BRCA records (MAF/VCF), implement a tested reader, design explainable fusion and then dashboard/report.

## Scope clarification for supervisor

- Does the final specification require **pixel-level segmentation**, or are lesion bounding boxes sufficient?
- Without matched imaging/genomic patient pairs, what may a simulated combined demonstration claim?
- What genomic format and evidence are required for the genetic-verification milestone?

For verified run values, version discrepancies, and evidence links, see [the 9 Nov reconciliation](DRIVE_GITHUB_AUDIT_2026-11-09.md).
