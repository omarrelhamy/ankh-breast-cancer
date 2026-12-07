# ANKH integration foundation — 22 November 2026

Issue #19. Separate stacked draft branch `feat/genomics-dashboard-integration`, based on genomic PR #16 commit `a7d673bd5b99c5fbebc2fcdeee3eced4509194ec`. Neither branch is merged by this task.

## Delivered

- Minimal FastAPI service: temporary VCF/MAF upload, provenance/hash/build checking, existing evidence engine, imaging JSON 1.0 adapter, independent combined JSON, HTML/JSON downloads and readiness.
- Plain responsive research dashboard: image/boxes/probability, explicit synthetic labels, genomic classification/condition/review/uncertainty, separate somatic oncogenicity, source/assembly/hash information, imports and exports.
- Repeatable public demos from the registered ClinVar GRCh38 20261115 ten-variant subset and the two open TCGA-BRCA MAFs. Synthetic imaging fixture has visible text labeling, fixture model identity and no checkpoint.
- Input bounds, cleanup, same-origin/no-store behavior and safe escaped export. Source data, uploaded images and generated patient-level artifacts are not added to Git.

## Requirements and evidence

| Requirement | Implementation / evidence |
| --- | --- |
| Preserve Agent 1 imaging work | No vision module, model, threshold or checkpoint edits; adapter consumes existing JSON only |
| Preserve genomic work | No edits to `genomics/`; existing 49-test suite retained |
| Safe upload | Streamed request/file/decompression limits, suffix/MIME checks, hash mismatch and malformed fixtures, temporary-file cleanup test |
| Independent evidence | Existing research contract; `unpaired_demo`, patient-specific confirmation false in API/UI/export |
| Imaging adapter | Strict schema + dimensions/boxes/finite probabilities/count consistency; original JSON preserved; no reclassification from rounded scores |
| Genomic evidence | Existing parser/catalog; uploaded JSON assertions rechecked allele-exactly; unknown stays unresolved; germline and somatic assertions separate |
| Dashboard | Two evidence panels, metadata, classification table, uncertainty, preview overlay and report controls |
| Real examples | 10 genuine ClinVar variants (5 benign, 5 P/LP), MAF files with 1/2 genuine somatic records, source hashes verified |
| Clinical boundaries | No matched cohorts/patients, diagnostic/subtype inference, or pathogenicity = current cancer rule |
| Reproduction | [Run/API/test guide](../dashboard/README.md), API tests, Chromium workflow and CI |

Local verification: **22 API integration tests passed** (including three public-data tests), **49 genomic tests passed** (including five public-data tests), syntax compilation passed. Local browser launch was blocked by executor socket restrictions; CI includes the real Chromium desktop/mobile workflow. Final CI outcomes are recorded on the integration PR and Issue #19.

## Remaining acceptance and scope

The app displays existing model outputs; it does not run imaging inference. No matched clinical cohort or archived real mammogram result was used for this task. Synthetic imaging is suitable for interface acceptance, not clinical accuracy evaluation. Import validation checks structure/consistency, not patient identity or the authenticity of model/checkpoint attribution. User-supplied genomic JSON cannot reverify its original file bytes; this is explicit in exports.

Catalog remains ten selected alleles. Complex VCF support/FASTA normalization, clinical validation, authentication/hosting and LLM reporting are separate work. Confirm with Paula whether 5+5 means variant classifications or diagnosed patients before treating the provisional demonstrations as client-case acceptance.
