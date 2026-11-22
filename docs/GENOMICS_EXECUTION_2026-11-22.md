# ANKH genomic execution — 22 November 2026

Branch: `feat/genomics-vcf-foundation`; draft PR #16. Engineering research prototype; no clinical validation or approved patient linkage. Read with the [integration contract](INTEGRATION_CONTRACT_V1.md) and [module usage](../genomics/README.md).

## Actual source acquisition

NCBI ClinVar GRCh38 `clinvar_20261115.vcf.gz` was downloaded from the official FTP HTTPS endpoint and verified against publisher MD5 `8aa64cd0c6b40a0fbed10f99bb51a9d7`. VCF header: 4.1; source ClinVar; reference GRCh38; fileDate 2026-11-15. Full compressed SHA256: `a0984d79c24a6735c6c709142e81672d41c673e3011cafb3ce16d8d5390d6d68`. A deterministic ten-record subset retains the entire header and unchanged original record lines. Subset SHA256: `81b17460e6ab9c8a77604ebfc466113aad57520547c1f43c44f1338070a8c79f`.

GDC API query constrained project TCGA-BRCA, data_type Masked Somatic Mutation and access open. The smallest retrieved file (`f40c0625-045a-4df8-a17e-ebbdc634567b`) was header-only: zero mutations, not counted as an ingested mutation example. Two further open files contain three genuine somatic records in total. Publisher MD5 and local SHA256 agree. Their headers identify `gdc-1.0.0`, annotation `gdc-2.0.0-aliquot-merged-masked`, filedate `20220517`; rows explicitly identify GRCh38. Observed GDC API status: release 46.0 (10 August 2026).

| GDC file accession | Mutation rows | SHA256 |
| --- | ---: | --- |
| [ae4e23d8-78a4-474f-9ccb-4242fff41438](https://api.gdc.cancer.gov/data/ae4e23d8-78a4-474f-9ccb-4242fff41438) | 1 | `768a372e1c43dd3c14e51b28ef1c377da4b942898c79252ecf0173f8dbe9e4f0` |
| [2fbe34fd-cea9-4d4e-90f3-2f7afc54c5c6](https://api.gdc.cancer.gov/data/2fbe34fd-cea9-4d4e-90f3-2f7afc54c5c6) | 2 | `82dbe63e6e3f91fdc9201893d11549ee2eb27a49001f6d1e6d9ff5a9233f56b8` |

File-accession metadata and exact download URLs are in [the source manifest](../genomics/sources/public_demo_manifest.json). Raw datasets, sample barcodes and generated genomic reports are not committed. The real MAF examples involve DCAF7, SEL1L3 and KLK5; they were selected as tiny parsing examples, not target-gene cancer evidence. A BRCA1/BRCA2/TP53-only filter correctly excludes them. This is not evidence that those genes or clinically important variants are absent from the cohort.

## Ten provisional variant demonstrations

Five benign and five pathogenic/likely pathogenic **variant interpretations**, not five benign and five malignant patients. Selection: single-ALT SNVs, target-gene quotas BRCA1 4 / BRCA2 4 / TP53 2, expert-panel or multiple-submitters/no-conflicts review. Selection is illustrative and deliberately balanced, not representative prevalence, diagnostic benchmarking or case ascertainment. The table lists variant reference accession metadata; allele coordinates/REF/ALT are reconstructed from verified source files locally. Conditions and complete review metadata are in the manifest and generated JSON.

| ClinVar Variation ID | Gene context | Source CLNSIG | Review |
| --- | --- | --- | --- |
| [209597](https://www.ncbi.nlm.nih.gov/clinvar/variation/209597/) | BRCA2:675|ZAR1L:646799|LOC106721785:106721785 | Benign | reviewed_by_expert_panel |
| [209598](https://www.ncbi.nlm.nih.gov/clinvar/variation/209598/) | BRCA2:675|ZAR1L:646799|LOC106721785:106721785 | Benign | reviewed_by_expert_panel |
| [940200](https://www.ncbi.nlm.nih.gov/clinvar/variation/940200/) | BRCA2:675|LOC106721785:106721785 | Likely_pathogenic | reviewed_by_expert_panel |
| [403704](https://www.ncbi.nlm.nih.gov/clinvar/variation/403704/) | BRCA2:675 | Likely_pathogenic | criteria_provided,_multiple_submitters,_no_conflicts |
| [35555](https://www.ncbi.nlm.nih.gov/clinvar/variation/35555/) | TP53:7157 | Benign | reviewed_by_expert_panel |
| [2431091](https://www.ncbi.nlm.nih.gov/clinvar/variation/2431091/) | TP53:7157 | Pathogenic | criteria_provided,_multiple_submitters,_no_conflicts |
| [209219](https://www.ncbi.nlm.nih.gov/clinvar/variation/209219/) | BRCA1:672 | Benign | reviewed_by_expert_panel |
| [209220](https://www.ncbi.nlm.nih.gov/clinvar/variation/209220/) | BRCA1:672 | Benign | reviewed_by_expert_panel |
| [55631](https://www.ncbi.nlm.nih.gov/clinvar/variation/55631/) | BRCA1:672 | Likely_pathogenic | reviewed_by_expert_panel |
| [55630](https://www.ncbi.nlm.nih.gov/clinvar/variation/55630/) | BRCA1:672 | Pathogenic | reviewed_by_expert_panel |

Important real example: Variation ID 2431091 has CLNSIG Pathogenic and ONC Uncertain_significance in this release. These refer to different evidence frameworks; both are preserved separately, as is ORIGIN. Neither is converted into a patient cancer diagnosis.

## Implementation and verification

- Existing VCF/MAF readers repaired and reused; existing report builder extended. Sample genotype columns now reject explicitly rather than being discarded. Invalid/multiallelic/symbolic calls, corrupt gzip and malformed records reject safely.
- Bounded gzip/plain ingestion; explicit caller-filter policy; minimal allele trimming; assembly validation; offline exact ClinVar lookup. Uploaded CLNSIG/GENEINFO do not create trusted clinical evidence.
- Source conditions, review status, raw/normalized significance, conflicts, origins and separate somatic assertions retained. MAF consequences are not pathogenicity. Unmatched evidence remains unavailable/unresolved.
- JSON schema and CLI with readable deterministic summaries; versioned imaging adapter and contract-compatible independent evidence report. No imaging source/checkpoint/threshold edits or inference/holdout runs.
- Local genomic suite: **49 tests passed**, including **5 real public-data acceptance tests**; synthetic malformed-input fixtures are explicitly synthetic. Syntax compilation passes. GitHub Actions adds Linux/Windows Python 3.11/3.12 offline jobs and a Linux real-download/hash/schema job. Local unchanged vision tests could not collect because this environment lacks cv2/torch; the pre-existing vision CI job remains enabled. Final CI result is reported on PR #16.

## Public access and research use

ClinVar is a public reference archive; NCBI requests attribution and professional review for medical use. We attribute NCBI ClinVar and the contributing submitters. GDC files were fetched through the unauthenticated public data endpoint only after official API metadata reported access open. Open masked somatic files are filtered and may omit low-quality/potential germline variants; absence is not a negative genetic result. No controlled data or access bypass was used. We acknowledge TCGA Research Network and NCI Genomic Data Commons.

Primary documentation:

- [ClinVar downloads](https://www.ncbi.nlm.nih.gov/clinvar/docs/downloads/) and [data use policy](https://www.ncbi.nlm.nih.gov/clinvar/docs/maintenance_use/)
- [ClinVar classification and conflicts](https://www.ncbi.nlm.nih.gov/clinvar/docs/clinsig/)
- [GDC MAF specification/access](https://docs.gdc.cancer.gov/Data/File_Formats/MAF_Format/)
- [GDC data access policies](https://gdc.cancer.gov/access-data/data-access-processes-and-tools)

## Remaining requirements and limits

Client clarification remains required for the meaning of 5+5 (patients vs variants), acceptance of masked somatic MAF alongside VCF, matched-data expectations, and whether a later LLM narrative is required. This implementation proceeds with a clearly labeled provisional variant demonstration; it does not claim client approval.

No matched CBIS-DDSM/TCGA patients, no genomic diagnostic model or subtype confirmation, no sensitivity/F1 claim from these examples, no full ClinVar annotation coverage. Catalog initially covers ten selected alleles only. No FASTA/reference verification, repeat left alignment, liftover, VCF sample/GT interpretation, multiallelic decomposition or structural-variant support. No REST server/dashboard or LLM service is implemented here.

Next: review PR #16, then wire `process_variants`, `adapt_imaging_v1` and `build_report` into the independent dashboard/API from issue #19. Confirm demonstration semantics with Paula before presenting the ten variants as satisfying a client patient-case requirement.
