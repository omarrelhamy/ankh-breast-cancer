# Requirements traceability — supervisor review, 29 November 2026

**Completed** means an implemented/recovered technical deliverable; it does not
mean supervisor acceptance or clinical validation. **Partial** means a useful
subset exists. **Outstanding** means the stated evidence or endpoint is absent.

Sources: [DA specification](briefs/project_specification.pdf),
[client minutes](briefs/client_brief.pdf),
[original Sprint 1](sprint-01/sprint_report.pdf).

| ID / requirement | Source | Status | Evidence and remaining condition |
| --- | --- | --- | --- |
| R1 Computer vision/CNN learning and breast-imaging research | Gradpr M1; Sprint 1 task 1 | Completed | [Paper I](README.md), [comparative research](../research/M3_COMPARATIVE_RESEARCH.md); student explanation/defense material recovered |
| R2 Imaging dataset selection and justification | DA §02; Gradpr M2; Sprint 1 task 2 | Completed | [Methodology](../methodology/README.md), CBIS-DDSM selection and prepared-source audit |
| R3 Image preparation, annotation QA and disjoint patients | DA §02; Gradpr M2 | Completed | [Paper II and QA records](../evidence/M3_RESULTS_AND_EVIDENCE.md); known source overlap corrected before training |
| R4 Initial/sample pretrained YOLO/EfficientNet test | Sprint 1 task 3 | Partial | Later trained-model output exists; original pretrained-only execution is not reclassified as identical evidence |
| R5 CNN training, baseline and comparative experiments | Gradpr M3; DA §02 | Completed | [Experiment register](../../experiments/README.md), frozen baseline and rejected candidates; no newly invented runs |
| R6 High image classification F1 on hidden validation | DA §04 example >85% | Outstanding | [Recorded endpoints](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/results/README.md) fall below target; the closed holdout is not rerun |
| R7 Bounding boxes and benign/malignant image output | DA §02–03 | Completed | [Existing pipeline](../../src/vision/pipeline.py), selected checkpoint adapter and schema 1.0 |
| R8 Trained segmentation | DA §01; minutes de-emphasize segmentation | Partial | Existing untrained foundation and validated polygon interface; masks/training/evaluation missing; scope needs supervisor decision |
| R9 Source authentic genomic examples and benchmarks | DA §02; Gradpr M2/M4 | Completed | TCGA MAF, ClinVar GRCh38, GIAB and SEQC2 manifests and hashes preserved |
| R10 Five benign + five pathogenic examples | Client follow-up | Completed at variant level | 5 benign + 3 likely pathogenic + 2 pathogenic ClinVar examples; not diagnosed patients |
| R11 Diagnosed-patient VCF cohort | DA clinical-mutation wording; client follow-up | Outstanding | No verified diagnosed-benign/malignant VCF cohort; no new extensive search or substitution presumed |
| R12 VCF/MAF parsing, filtering, genotype and allele-exact annotation | DA §02–03 | Completed within declared scope | [Genomic implementation](../../src/genomics/README.md), provenance gates, trusted local catalogs and actual automated checks |
| R13 Complex VCF handling | DA §04 | Partial | gzip, supported single-sample multiallelic/SV handling; unsupported multisample/polyploid/gVCF and broad SV interpretation remain bounded/rejected |
| R14 Reproducible normalization and technical validation | Gradpr methods/evaluation | Completed within tested scope | [GIAB](../evidence/GIAB_VALIDATION_2026-11-24.json), [reference20](../evidence/REFERENCE_ACCEPTANCE_2026-11-24.json); not clinical accuracy |
| R15 Shared image/genomic JSON interface | DA §04; Sprint 2 goal 1 | Completed | [ankh.multimodal.v1](../../src/dashboard/schemas/multimodal.v1.schema.json), original imaging 1.0 and nested genomic integration envelope |
| R16 Simultaneous image/VCF upload and current checkpoint wiring | DA §03; Sprint 2 goals | Completed technically | Real selected weights + real unannotated development mammogram + authentic ClinVar passed live endpoint/export checks; no patient validation inferred |
| R17 Cross-modality evidence comparison | DA §02–03; Gradpr §03 | Completed as independent evidence | Deterministic comparison, explicit missing/conflicting evidence and unverified pairing |
| R18 Patient-level concordance and molecular subtype confirmation | DA §01–03 | Outstanding | No verified shared patient/tumor identity or subtype assay; status remains not_evaluable |
| R19 Preserved interactive dashboard and export | DA §02–04 | Completed | [Application](../../src/dashboard/README.md), upload flows, source evidence, HTML and JSON exports |
| R20 LLM-orchestrated report | DA §02–03 | Partial | Optional constrained synthesis and deterministic fallback implemented; provider credentials/live-provider verification absent |
| R21 Cloud-container-capable application | DA §04 | Partial | Container recipe, startup checks and CI; no hosting target or production deployment supplied |
| R22 Academic papers, presentation and progress handoff | Gradpr expected deliverables | Completed as prepared review material | [Recovered submission](README.md), [meeting progress report](SUPERVISOR_PROGRESS_2026-11-29.md); no approval claim |
| R23 Reproducibility and professional repository | All documents | Completed for integration review | Pinned source revisions, retained locks, configuration, [audit](../evidence/CONSOLIDATION_AUDIT_2026-11-28.json) and [verification receipt](../evidence/consolidation_verification_2026-11-28.json) |

The independent-modality approach is preserved. A pathogenic germline allele is
susceptibility evidence, not proof of current breast cancer. No combined
probability, subtype confirmation, clinical sensitivity/specificity or fabricated
patient pairing is used to mark an outstanding requirement complete.
