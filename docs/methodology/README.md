# Methodology

| Workstream | Existing method and evidence | Reproduction boundary |
| --- | --- | --- |
| Imaging dataset selection | [Paper I](https://drive.google.com/file/d/1MqgVDlckrvzXvGkNpbMhcKBaYLmTm3Sj/view), [data/Drive audit](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/DRIVE_GITHUB_AUDIT_2026-11-09.md) | CBIS-DDSM selected; source and prepared representations differ |
| Image preparation and patient splits | [Paper II](https://drive.google.com/file/d/1td8Xp6oIIK4QETjH9kvWqhSDrlbqftxa/view), [vision methods](../../src/vision/README.md), [cohort amendment](COHORT_AMENDMENT_V2.md) | 31 source-overlap patients corrected before training; 355 development image records canonicalized to 348 unique images without changing 405 lesions |
| Imaging training/evaluation | [Comparative research](../research/M3_COMPARATIVE_RESEARCH.md), [execution state](../evidence/M3_HOLDOUT_EXECUTION_RECORD.md), [final imaging freeze](../../experiments/results/final_imaging_freeze_2026_11_28.json) | Patient isolation, original weights and thresholds retained; final holdout not rerun |
| Genomic parsing and annotation | [VCF methodology](GENOMICS_VCF_METHODOLOGY.md), [final application contract](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/FINAL_APPLICATION_DELIVERY_2026-11-28.md), [source implementation](../../src/genomics/pipeline.py) | GRCh38, source hashes, minimal trimming and exact alleles; no implicit liftover |
| Genomic normalization/validation | [HTS adapter](../../src/genomics/prepare_sample_vcf.py), [reference acceptance](../evidence/REFERENCE_ACCEPTANCE_2026-11-24.json), [genomic handoff](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/GENOMICS_FROZEN_HANDOFF_2026-11-25.md) | Optional reference-checked normalization is separate from basic trimming; shared-HTSlib GT agreement is not independent biological accuracy |
| Multimodal integration | [Shared schema](../../src/dashboard/schemas/multimodal.v1.schema.json), [integration boundary](../../src/dashboard/integration.py), [selected imaging configuration](../../configs/imaging-release.example.json) | Independent evidence comparison with unverified pairing; combined probability null and subtype not evaluable |

Compressed inputs are bounded. Opt-in multiallelic handling preserves original
single-sample GT and AD/PL indices. Supported symbolic SVs and breakends are
unresolved observations, not inferred CNV dosage or pathogenicity. Multisample,
polyploid/gVCF and broader structural interpretation require explicit preprocessing.

The supplied project documents differ on segmentation emphasis. The DA brief
requests it; the client minutes emphasize classification. The repository contains
an untrained supervised-segmentation foundation and polygon interface. Neither
bounding boxes nor resized annotation masks establish a trained segmentation model.

[Complete original academic catalog by topic](../academic/DELIVERABLES_BY_TOPIC.md).
