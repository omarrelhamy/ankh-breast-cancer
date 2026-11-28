# Methodology

| Workstream | Existing method and evidence | Reproduction boundary |
| --- | --- | --- |
| Imaging dataset selection | [Paper I](https://drive.google.com/file/d/1MqgVDlckrvzXvGkNpbMhcKBaYLmTm3Sj/view), [data/Drive audit](../docs/DRIVE_GITHUB_AUDIT_2026-11-09.md) | CBIS-DDSM selected; source and prepared representations differ |
| Image preparation and patient splits | [Paper II](https://drive.google.com/file/d/1td8Xp6oIIK4QETjH9kvWqhSDrlbqftxa/view), [vision methods](../vision/README.md), [cohort amendment](../docs/TASK3D_COHORT_AMENDMENT_V2.md) | 31 source-overlap patients corrected before training; 355 development image records canonicalized to 348 unique images without changing 405 lesions |
| Imaging training/evaluation | [Comparative research](../docs/M3_COMPARATIVE_RESEARCH.md), [execution state](../docs/EXECUTION_STATE.md), [final imaging freeze](../experiments/results/final_imaging_freeze_2026_11_28.json) | Patient isolation, original weights and thresholds retained; final holdout not rerun |
| Genomic parsing and annotation | [VCF methodology](../docs/GENOMICS_VCF_METHODOLOGY_2026-11-22.md), [final application contract](../docs/FINAL_APPLICATION_DELIVERY_2026-11-28.md), [source implementation](../genomics/pipeline.py) | GRCh38, source hashes, minimal trimming and exact alleles; no implicit liftover |
| Genomic normalization/validation | [HTS adapter](../genomics/prepare_sample_vcf.py), [reference acceptance](../docs/REFERENCE_ACCEPTANCE_2026-11-24.json), [genomic handoff](../docs/GENOMICS_FROZEN_HANDOFF_2026-11-25.md) | Optional reference-checked normalization is separate from basic trimming; shared-HTSlib GT agreement is not independent biological accuracy |
| Multimodal integration | [Shared schema](../dashboard/schemas/multimodal.v1.schema.json), [integration boundary](../dashboard/integration.py), [selected imaging configuration](../configs/imaging-release.example.json) | Independent evidence comparison with unverified pairing; combined probability null and subtype not evaluable |

Compressed inputs are bounded. Opt-in multiallelic handling preserves original
single-sample GT and AD/PL indices. Supported symbolic SVs and breakends are
unresolved observations, not inferred CNV dosage or pathogenicity. Multisample,
polyploid/gVCF and broader structural interpretation require explicit preprocessing.

The supplied project documents differ on segmentation emphasis. The DA brief
requests it; the client minutes emphasize classification. The repository contains
an untrained supervised-segmentation foundation and polygon interface. Neither
bounding boxes nor resized annotation masks establish a trained segmentation model.

[Complete original academic catalog by topic](../academic/DELIVERABLES_BY_TOPIC.md).
