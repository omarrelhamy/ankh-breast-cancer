# Genomics finalization — 2 December 2026

PR #26 now includes the [supervisor genomics handoff](docs/GENOMICS_FINALIZATION_2026-12-02.md)
with tested lightweight startup, existing demonstration inputs, local and CI
verification, and the checkpoint compatibility boundary. The diagnosed 5+5
patient VCF cohort, verified patient linkage and clinical validation remain open.

# Current integration state — 28 November 2026

The supervisor integration branch consolidates PR #22 at `ab7f1f4`, PR #16 at
`672d329` and the complete imaging PR #21 snapshot at `076f84a`. Main and all
active training branches remain untouched. The original YOLOv8s/B4 checkpoints
were retrieved and matched their frozen SHA256 values. Simultaneous upload with
actual model inference, a labelled synthetic image and authentic ClinVar catalog
completed successfully, including HTML/JSON export.

Recovered existing Paper I, Paper II, presentation, defense notes and submission
manifest correct the earlier pending-document state below. Current navigation:
[overview](README.md), [academic](academic/README.md), [requirements](academic/REQUIREMENTS_TRACEABILITY.md),
[meeting demonstration](docs/DEMO_2026-11-29.md), [measured checks](results/consolidation_verification_2026-11-28.json).
No clinical pairing, subtype confirmation, improved model accuracy, trained
segmentation, formal academic acceptance or hosted deployment is claimed.

## Historical project-state entries

# ANKH — Project state

**Recorded:** 22 November 2026  
**Current milestone:** M3 imaging — technical evaluation completed; academic report/presentation and supervisor review pending.

## Verified imaging status

- **M1:** Computer vision and dataset-selection literature review prepared as a separate Sprint 1 report.
- **M2:** CBIS-DDSM prepared as 3,103 mammograms and 3,567 lesion instances. Patient split overlaps corrected, cleaned manifest hashed, 80 resized-mask cases screened (one unusable mask excluded).
- **M3:** Original YOLOv8s and EfficientNet-B4 trained and evaluated. ResNet-50 comparator trained and archived. One detector fine-tuning candidate rejected. Model checkpoints and evaluation settings frozen before one independent holdout run.
- **M4:** Genomic VCF/MAF research module implemented on draft PR #16 with verified public examples and tests; dashboard/API and matched-data clinical validation remain unimplemented.

## Frozen M3 test results

Holdout: 349 patients / 709 mammograms / 787 lesions.

| Component | Precision | Recall | F1 | AUC |
| --- | ---: | ---: | ---: | ---: |
| Detector at confidence 0.05 / IoU 0.5 | 0.1354 | 0.4879 | 0.2120 | N/A |
| Classifier, annotated crops at threshold 0.44 | 0.5835 | 0.8173 | 0.6809 | 0.8059 |
| Full mammogram pipeline at classifier threshold 0.36 | 0.5051 | 0.8311 | 0.6284 | 0.6966 |

Detector mAP@0.5: 0.2722. Historical validation classifier F1: 0.7268; historical calibrated validation pipeline F1: 0.6449. The aspirational classifier F1 values of 0.80/0.85 were not met; the formal acceptance criterion and evaluation unit still require supervisor confirmation.

**Key limitations:** missed calcifications, low fixed-threshold detector precision, unmatched boxes, and 27 malignant-labeled mammograms with no retained detection. This is a university research prototype, **not** a clinically validated screening device.

## Evidence and next submission work

- [Handoff navigation, Sprint 1 files and archived experiments](docs/README.md)
- [Repository checks](docs/VERIFICATION.md)
- [Complete M3 metrics, figures, configuration hashes and links](docs/M3_RESULTS_AND_EVIDENCE.md)
- [Verified technical execution record](docs/EXECUTION_STATE.md)
- [Comparative literature and methods](docs/M3_COMPARATIVE_RESEARCH.md)
- [Milestone register](docs/DELIVERABLES.md)
- [Academic roadmap / supervisor decisions](docs/ROADMAP.md)

**Next:** Write the Milestone 3 final academic report, create the presentation and defense notes, then obtain supervisor review. Do not rerun holdout, tune on test outcomes or restart training under this milestone. GitHub document updates are not a claim of supervisor acceptance.

**Genomic phase:** no verified patient linkage exists between current CBIS-DDSM images and proposed TCGA-BRCA variant records. The next phase must begin with accessible variant data, explicit evidence semantics and scope approval.

## Genomic engineering update — 22 November 2026

Verified ClinVar GRCh38 release 20261115 and two open TCGA-BRCA masked somatic MAFs. Ten provisional ClinVar variant interpretations (5 benign, 5 pathogenic/likely pathogenic) and three genuine MAF mutation rows processed. Provenance, hashes, schema, allele-exact offline evidence, uncertainty handling, summary CLI and contract adapter are implemented. Local genomic suite: 49 passed including 5 real-data tests. No patient matching/diagnosis claims. [Execution evidence and remaining decisions](docs/GENOMICS_EXECUTION_2026-11-22.md). Imaging artifacts/metrics remain frozen.


## Genomic validation update — 23 November 2026

PR #16 extended with single-sample biallelic GT/quality handling, optional QUAL/DP/GQ exclusion policies, authentic VUS/conflict catalog and explicit subtype non-evaluability. Original ClinVar/TCGA sources and passing tests preserved. **65 local tests passed**, including pinned public data/schema and paired-source audit. TCIA metadata: 84 MR/PAM50 overlaps, one MG/PAM50 overlap; existing MAF cases overlap neither. Complex SV/multiallelic VCF, authentic sample-genotype benchmark and patient-level subtype validation remain unmet. [Methodology and integration rules](docs/GENOMICS_VALIDATION_2026-11-23.md). Imaging and dashboard PR #22 unchanged.

## Thursday genomic handoff — prepared 23 November for 26 November 2026

[Student-friendly methodology and defense handoff](docs/THURSDAY_VCF_HANDOFF_2026-11-26.md) maps DA Sections 01–04 and the supplied client brief to actual evidence, explains ClinVar/TCGA semantics, records supported processing and prioritizes complex-VCF and paired-cohort gaps. Fresh official-source acquisition, hashes, TCIA audit and all 65 genomic tests passed with zero skips on 23 November. No new clinical-performance claim, genomic training, dashboard redesign or merge. Existing scientific method and implementation retained.

## Genomic execution — 24 November 2026

Added frozen uv/pysam runtime, explicit sample selection, bcftools multiallelic preprocessing and optional reference validation. Acquired authentic GIAB CMRG VCF (technical germline benchmark, no diagnosis). Parsed 27,939 input records; prepared 1,000; 958 overlapping original biallelic GT comparisons agree, zero disagree. Unsupported/budget counts recorded. Original 65 tests plus seven HTS checks passed locally. GDC query: 15,234 TCGA-BRCA VCFs, all controlled; unauthenticated download 403. No diagnosed 5+5 VCF cohort obtained; alternative demonstration requires Paula's approval. Real GRCh38 reference normalization and SV interpretation remain gaps. [Methodology, results and student explanation](docs/GENOMICS_DELIVERY_2026-11-24.md). No imaging/dashboard changes or merge.

## Real-reference acceptance — 24 November 2026

Added authentic hg38 chr1-prefix normalization acceptance: 20/20 REF, haplotype-equivalence and genotype checks pass independently using Python strings. Added SEQC2 cell-line consensus VCF acquisition and explicit whole-file rejection evidence (nonstandard combined FILTER); no diagnosed patient labels fabricated. 76 local checks pass (original 65 + 11 HTS checks). [Final methods, source-by-source label audit and Thursday handoff](docs/GENOMICS_FINAL_ACCEPTANCE_2026-11-24.md). 5+5 diagnosed patient VCFs remain unavailable; no subtype validation, dashboard changes or merge.

## Genomic interface freeze — 25 November 2026

Frozen ankh.genomics.integration.v1 envelope and schema, opt-in exact-source SEQC2 HighConf/MedConf policy, eight genuine-source integration examples and consolidated developer/Thursday handoff. 81 local checks pass (65 originals + 16 HTS). Strict SEQC2 rejection preserved; opt-in high_only retains 1467/1625 and high_and_medium retains 1625/1625. Final scoped data audit still leaves diagnosed 5+5 VCFs outstanding; no approved substitution or clinical/subtype validation. [Frozen handoff](docs/GENOMICS_FROZEN_HANDOFF_2026-11-25.md). No dashboard rewrite, imaging change or merge.


## Genomics and application integration — 28 November 2026

PR #22 continues from its existing dashboard plus PR #16 at `672d329`. Added
joint mammogram/VCF uploads, local frozen-model adapter, genotype-preserving
annotation boundary, multiallelic and unresolved structural call parsing,
versioned multimodal schema, deterministic independent-evidence comparison,
constrained LLM synthesis/fallback, optional polygon overlays, exports and
local container configuration. Existing dashboard styling and imaging 1.0
outputs are preserved. Public examples remain unpaired demonstrations.

See `docs/FINAL_APPLICATION_DELIVERY_2026-11-28.md` for measured checks and explicit
runtime/data limitations. No merge or clinical-validation claim.
