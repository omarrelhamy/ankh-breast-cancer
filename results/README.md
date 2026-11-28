# Results and evidence

| Endpoint | Result | Authoritative record |
| --- | --- | --- |
| Original B4 development classifier, 405 lesion crops | F1 0.726790, AUC 0.835019 | [M3 evidence](../docs/M3_RESULTS_AND_EVIDENCE.md) |
| ResNet crop reference, same 405 crops | F1 0.754717 at 0.48 | [Model freeze](../experiments/results/imaging_model_freeze_2026_11_24.json) |
| Selected full pipeline, corrected 348 development mammograms | F1 0.645933 at 0.36 | [Final freeze](../experiments/results/final_imaging_freeze_2026_11_28.json) |
| B4 frozen-feature/KNN candidate | F1 0.677215, rejected | [November 28 optimization](../experiments/FINAL_IMAGING_OPTIMIZATION_2026_11_28.md) |
| Cached detector postprocessing | Grouped-selection OOF F1 0.644231; exploratory 0.649038 did not justify promotion | [Cached optimization evidence](../experiments/results/final_cached_postprocess_2026_11_28.json) |
| Historical holdout full-image pipeline, 709 mammograms | F1 0.628352, AUC 0.696584 | [Frozen execution record](../docs/EXECUTION_STATE.md) |
| Historical holdout B4 classifier, 787 annotated crops | F1 0.680908, AUC 0.805945 | [M3 results](../docs/M3_RESULTS_AND_EVIDENCE.md) |
| GIAB genotype technical comparison | 958/958 comparable biallelic calls agree | [GIAB validation](../docs/GIAB_VALIDATION_2026-11-24.json) |
| Authentic reference-aware checks | 20/20 REF, haplotype-equivalence and genotype checks | [Reference acceptance](../docs/REFERENCE_ACCEPTANCE_2026-11-24.json) |
| SEQC2 source confidence policy | 1467/1625 high-only; 1625/1625 high+medium | [Frozen genomic acceptance](../docs/FINAL_INTEGRATION_ACCEPTANCE_2026-11-25.json) |
| ClinVar mutation evidence | 5 benign, 3 likely pathogenic, 2 pathogenic; separate uncertain/conflicting examples | [Reviewed source manifest](../genomics/sources/public_demo_manifest.json) |
| Current software and demonstration checks | See measured meeting receipt and PR checks | [Verification receipt](consolidation_verification_2026-11-28.json) |

No scores are recomputed from the closed holdout. No inferred genomic accuracy,
combined clinical score or subtype-confirmation metric is reported. GIAB is a
technical germline benchmark, SEQC2 is cell-line material, and ClinVar classifies
variants. None substitutes for diagnosed benign/malignant breast patient VCFs.
The detector's historical mAP50 and fixed-threshold F1 are distinct endpoints.

Failure analyses, rejected trials, bootstrap uncertainty and data-availability
limitations remain linked through [experiments](../experiments/README.md). Raw
predictions, medical images and weights remain outside Git.

[Complete original academic catalog by topic](../academic/DELIVERABLES_BY_TOPIC.md).

[Real-mammogram joint endpoint verification](real_mammogram_demonstration_2026-11-28.json): actual selected weights, unannotated development image, authentic ClinVar and both exports; independent pairing, no clinical accuracy claim.
