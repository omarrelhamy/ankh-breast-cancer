# VCF research, validation and integration methodology — 23 November 2026

Scope: DA Sections 02–04; PR #16; issues #6/#17/#18. This update supersedes earlier statements that all genotype columns are unsupported. Imaging and dashboard PR #22 were not modified. Methodology deliverable is prepared before 27 November; this is not acceptance of all DA criteria.

## Method

1. Reacquire the pinned official ClinVar GRCh38 release (20261115), verify publisher MD5 and SHA256, and extract unchanged header/records by Variation ID. Preserve the original ten-record catalog and its exact hash. Add a separately hashed two-record VUS/conflict benchmark. These are pre-annotated variant catalogs, not sequenced clinical patient VCFs or a diagnostic gold standard.
2. Independently verify two open NCI GDC TCGA-BRCA masked somatic MAFs against their pinned hashes. Never rename MAF to VCF. Preserve MAF indel coordinates without inventing a VCF anchor.
3. Require source/accession/version/assembly/format/hash metadata before parsing. Support bounded plain/gzip VCF 4.0–4.3 sequence alleles and a single sample when explicitly enabled. Verify the exact reference-build header against provenance; do not imply FASTA REF validation. Unknown assembly and build mismatches fail.
4. Apply site FILTER first: PASS is retained; `.` requires explicit `allow_unfiltered`. Failed filters cannot be overridden. Parse sample GT/DP/GQ/AD/PL/PS/FT with declared types/cardinalities. Keep sample identifiers out of JSON. Only complete haploid/diploid calls containing ALT can be retained. Partial/no-call and reference-only calls are counted as exclusions. Phase is preserved, not used to infer haplotypes. FT must pass if present. QUAL, DP and GQ thresholds are optional, nonnegative integers; missing metrics fail any requested threshold. No clinically validated universal cutoffs are asserted.
5. Annotate via exact (build, chromosome, position, REF, ALT) lookup after minimal common-base trimming. Never accept uploaded INFO classifications as trusted clinical annotation. Separate germline CLNSIG, somatic ONC and somatic SCI, retaining condition, review status, origins, conflict detail and source provenance. VUS/conflicting/unmatched records remain unresolved. A catalog with QUAL/FILTER `.` establishes no sample call quality or carrier state.
6. Validate evidence JSON and report boundaries. Evaluate authentic examples alongside synthetic malformed/quality/genotype adversarial cases. Expected ClinVar labels come from the same pinned source: this measures extraction/interpretation consistency, not independent annotation accuracy or clinical sensitivity/specificity.

## Measured results

- Original ClinVar subset: **10/10 retained** under explicit unfiltered catalog policy; **5 benign, 3 likely pathogenic, 2 pathogenic**. All source gene, condition, review-status, origin and classification fields agree with the pinned manifest. QUAL/FILTER are missing (`.`); there are no sample genotypes.
- Additional real BRCA2 benchmark: Variation **2174981**, GRCh38 13:32315355 A>G, VUS, single submitter; Variation **882070**, 13:32315487 G>T, conflicting, uncertain significance (2) versus likely benign (3) submissions. **2/2 retained, 2/2 unresolved**. Neither is relabelled benign or pathogenic.
- Two GDC masked somatic MAFs: **3/3 mutation rows retained** by the explicit demonstration policy. **0/3 allele-exact matches** in the original ten-allele ClinVar catalog; all retain `unavailable` classification. Their consequences do not establish oncogenicity or susceptibility.
- The original ten-allele hash is unchanged: `81b17460e6ab9c8a77604ebfc466113aad57520547c1f43c44f1338070a8c79f`. Supplemental catalog hash and source URLs are in `genomics/sources/public_demo_manifest.json`.
- Full local suite: **65 tests passed, zero skips**, including nine real-data/schema/paired-metadata checks. Compilation, pinned acquisition, metadata audit and CLI emission passed. Original 49 tests preserved. Full reproduction commands below; no genomic classifier was trained and no imaging evaluation was run.

## What the records support

| Evidence | Permitted interpretation | Unsupported interpretation |
| --- | --- | --- |
| ClinVar germline classification | Source-reported variant/condition assertion; possible hereditary susceptibility context if a validated germline call is later supplied | Current cancer diagnosis, carrier status from a site-only catalog, breast tumor subtype |
| TP53 Variation 2431091 | Germline classification field is pathogenic; separately reported somatic oncogenicity is uncertain; ORIGIN is somatic in the pinned record | Converting CLNSIG to somatic oncogenicity or a hereditary diagnosis |
| TCGA masked somatic MAF | A source-reported tumor mutation and consequence, within masking limitations | Confirmed inherited mutation, absence of cancer from no matching allele, PAM50 subtype |
| BRCA2 VUS/conflict benchmark | Unresolved variant evidence with source/review context | Clinical reassurance or pathogenic classification |

BRCA1/2 susceptibility and subtype are distinct. ER/PR/HER2 tissue assays and expression-derived PAM50 describe different subtype constructs; they must remain separately named. A BRCA1 alteration is not a deterministic triple-negative rule. A TP53 alteration is not a subtype label. A somatic mutation consequence is not an independently curated clinical-impact assertion. ClinVar gene/condition strings are retained without claiming condition-specific assertions can be reconstructed from aggregate pipe-delimited fields; finer RCV/SCV evidence is a remaining task.

## Paired-data investigation: verified metadata, not hypothetical links

Downloaded and hashed TCIA's radiogenomics imaging digest and PAM50 workbook. The reproducible audit emits aggregate counts only; raw public identifiers are not committed.

| Pinned metadata | Actual count |
| --- | ---: |
| PAM50 workbook rows with labels | 100 |
| Imaging series / unique imaged patients | 1,129 / 91 |
| Patients with MR / MG | 91 / 1 |
| MR patients intersecting PAM50 labels | 84 |
| MG patients intersecting PAM50 labels | 1 |
| Existing two MAF cases intersecting labelled MR / MG | 0 / 0 |

PAM50 workbook composition: LumA 61, LumB 13, Basal 13, Her2 8, Normal 5. `Normal` is a molecular expression label, **not a benign patient control**. These 100 workbook rows are not 100 imaging-matched patients.

TCIA's parent TCGA-BRCA collection lists 139 subjects and both MR/MG. The 91-patient radiogenomics subset is principally an MRI resource; its single labelled MG patient is insufficient for a defensible mammography subtype performance estimate. Parent-collection MG coverage is not inferred from subset counts. Imaging/genomics can in principle be linked using TCGA identifiers, but specimen/tumor, timepoint, laterality, actual image availability and access must be audited. No DICOMs or individual patient VCFs were acquired here; a new TCGA cohort must be sourced before patient-level testing. CBIS-DDSM has no verified linkage to TCGA. Applying the existing 2D mammography model to MRI would require a separate validated task. No patient-level subtype confirmation is currently demonstrated.

See `GENOMICS_PAIRED_SOURCE_AUDIT_2026-11-23.json` for source URLs and SHA256s. The published 91-MRI study (PMID 27853751) independently describes 84 molecular-subtype cases; it is context, not a performance result for ANKH.

## Interface and cross-reference rules

Input: `process_variants(path, provenance, file_format='VCF'|'MAF', catalog=..., genes=None, allow_unfiltered=False, min_qual=None, min_dp=None, min_gq=None)`. Quality thresholds apply only to VCF. A site-only file with a requested DP/GQ threshold fails the missing-metric policy. `read_vcf(..., allow_samples=True)` enables exactly one sample; the legacy low-level default still rejects sample columns.

Output: existing `ankh.genomics.v1` envelope, source provenance, reference build, variants, input/retained/exclusion counts, explicit filter policy and warnings. Additive optional VCF fields: `quality` and `sample_call` (`genotype`, `state`, `ploidy`, `phased`, supplied validated quality fields). The JSON schema specifies their types. Sample IDs are omitted. No imaging schema 1.0 change.

The existing report builder keeps `linkage_status='unpaired_demo'` and `patient_specific_confirmation=false`; it now emits `subtype_validation.status='not_evaluable'`, `subtype=null` and machine-readable reasons. User-provided subtype/linkage flags cannot promote that status. It must not multiply/fuse genomic evidence with imaging probability, change thresholds, infer benignity from absent evidence, infer a shared patient from matching filenames, or let an LLM invent a diagnosis.

A later paired engine requires: audited pseudonymous same-patient **and same tumor/specimen/timepoint** linkage; assay-specific independent ER/PR/HER2 or expression labels with provenance; explicit subtype model/task and calibration; patient-isolated development/test sets; predeclared concordance/conflict/missing-evidence rules. It may report source-labelled subtype and research concordance after those checks; this does not make a benign/malignant imaging model a subtype predictor or constitute clinical validation. A benign/malignant score alone cannot be compared as a subtype prediction. No automatic subtype confirmation is authorized by the current data.

## Exact remaining DA gaps

1. **Complex VCF acceptance is not complete.** Multiallelic decomposition (Number A/R/G remapping), multisample selection/tumor-normal handling, polyploid/mixed-phasing genotypes, symbolic SV/CNV, breakends, spanning-deletion `*`, gVCF blocks, arbitrary FORMAT fields, BCF and VCF 4.4/4.5 remain explicitly unsupported. SV cross-reference in DA Section 03 is therefore unmet. Declared INFO Number/Type is not generically validated. Safe rejection prevents corruption but is not successful complex parsing.
2. No FASTA REF validation, repeat left alignment, transcript consequence annotation or liftover; minimal trimming is not complete normalization. The reviewed catalogs contain only 12 alleles across two separately pinned catalogs. No independent clinically labelled VCF cohort or real sample-genotype benchmark has been acquired; genotype tests are synthetic. This is not production-scale WGS support (20 MB input and 10,000-record bounds).
3. Germline susceptibility, somatic clinical interpretation and molecular subtype require different data and evidence. Current representative catalogs/MAFs satisfy source access demonstrations; they do not supply a paired subtype-validation cohort.
4. No patient-matched mammography + VCF + subtype benchmark, subtype-trained imaging output, fusion calibration or measured subtype validation exists. TCIA metadata shows a feasible research route, not completed validation.
5. Client meaning of five benign/five malignant cases remains unresolved: ten variant interpretations are not ten diagnosed patients. No invented case series or genomic classifier addresses that gap.

## Reproduction

From the PR branch, Python 3.11/3.12:

```bash
python -m pip install jsonschema==4.23.0
python -m genomics.acquire_public_demo --out-dir /tmp/ankh-public
python -m genomics.audit_paired_sources --data-dir /tmp/ankh-public
ANKH_PUBLIC_DEMO_DIR=/tmp/ankh-public ANKH_PAIRED_SOURCE_DIR=/tmp/ankh-public python -m unittest discover -s genomics/tests -v
python -m compileall -q genomics
python -m genomics.pipeline /tmp/ankh-public/clinvar_demo.vcf --format VCF --provenance /tmp/ankh-public/clinvar_demo.provenance.json --catalog /tmp/ankh-public/clinvar_demo.vcf --catalog-provenance /tmp/ankh-public/clinvar_demo.provenance.json --allow-unfiltered --out /tmp/evidence.json
```

Keep downloads/workbooks/output JSON outside Git. Shell environment-variable syntax above is POSIX; CI declares these variables portably. Outputs refuse to overwrite existing evidence files. Existing six-job CI is extended to audit the pinned metadata before its real-data tests.

## Authoritative sources

- Original supplied DA, Sections 02–04: representative/pre-annotated VCFs, mutation annotation, subtype cross-reference and complex VCF acceptance.
- VCF 4.3 specification: https://samtools.github.io/hts-specs/VCFv4.3.pdf
- ClinVar source files and per-variant links: `genomics/sources/public_demo_manifest.json`; official format/classification/review context: https://www.ncbi.nlm.nih.gov/clinvar/docs/downloads/ ; https://www.ncbi.nlm.nih.gov/clinvar/docs/clinsig/ ; https://www.ncbi.nlm.nih.gov/clinvar/docs/review_status/
- GDC masked somatic MAF processing and limitations: https://docs.gdc.cancer.gov/Data/File_Formats/MAF_Format/
- TCIA parent and radiogenomics subset: https://www.cancerimagingarchive.net/collection/tcga-brca/ ; https://www.cancerimagingarchive.net/analysis-result/tcga-breast-radiogenomics/
- Primary radiogenomics study: https://pubmed.ncbi.nlm.nih.gov/27853751/ (MRI; subtype labels, not VCF-derived subtype).
- NCI subtype biomarker context: https://www.cancer.gov/types/breast/diagnosis/breast-cancer-biomarker-tests ; inherited BRCA risk: https://www.cancer.gov/about-cancer/causes-prevention/genetics/brca-fact-sheet

## Pinned allele evidence

Exact source strings below are public variant metadata, not patient records. For each Variation ID, the canonical source is `https://www.ncbi.nlm.nih.gov/clinvar/variation/<ID>/`; the pinned release controls reproducible interpretation, since live assertions can change.
| Variation ID | GRCh38 allele | Gene(s) | Source classification | Review status | Condition |
| --- | --- | --- | --- | --- | --- |
| 209597 | 13:32314943 A>G | BRCA2:675; ZAR1L:646799; LOC106721785:106721785 | Benign | reviewed_by_expert_panel | Breast-ovarian_cancer,_familial,_susceptibility_to,_2 |
| 209598 | 13:32315226 G>A | BRCA2:675; ZAR1L:646799; LOC106721785:106721785 | Benign | reviewed_by_expert_panel | not_provided; Breast-ovarian_cancer,_familial,_susceptibility_to,_2 |
| 940200 | 13:32315668 G>A | BRCA2:675; LOC106721785:106721785 | Likely_pathogenic | reviewed_by_expert_panel | BRCA2-related_cancer_predisposition; Hereditary_breast_ovarian_cancer_syndrome; Hereditary_cancer-predisposing_syndrome |
| 403704 | 13:32316421 G>A | BRCA2:675 | Likely_pathogenic | criteria_provided,_multiple_submitters,_no_conflicts | BRCA2-related_cancer_predisposition; Breast-ovarian_cancer,_familial,_susceptibility_to,_2; Familial_cancer_of_breast |
| 35555 | 17:7668434 T>G | TP53:7157 | Benign | reviewed_by_expert_panel | TP53-related_disorder; Hereditary_cancer-predisposing_syndrome; not_provided; Basal_cell_carcinoma,_susceptibility_to,_7; Li-Fraumeni_syndrome_1; Li-Fraumeni_syndrome |
| 2431091 | 17:7670658 T>A | TP53:7157 | Pathogenic | criteria_provided,_multiple_submitters,_no_conflicts | Li-Fraumeni_syndrome_1; Lung_adenocarcinoma |
| 209219 | 17:43039471 G>A | BRCA1:672 | Benign | reviewed_by_expert_panel | Breast-ovarian_cancer,_familial,_susceptibility_to,_1 |
| 209220 | 17:43039818 G>A | BRCA1:672 | Benign | reviewed_by_expert_panel | Breast-ovarian_cancer,_familial,_susceptibility_to,_1 |
| 55631 | 17:43045709 A>G | BRCA1:672 | Likely_pathogenic | reviewed_by_expert_panel | Hereditary_cancer-predisposing_syndrome; Breast-ovarian_cancer,_familial,_susceptibility_to,_1; BRCA1-related_cancer_predisposition; not_provided; Hereditary_breast_ovarian_cancer_syndrome; Familial_cancer_of_breast |
| 55630 | 17:43045711 G>C | BRCA1:672 | Pathogenic | reviewed_by_expert_panel | Hereditary_cancer-predisposing_syndrome; Breast-ovarian_cancer,_familial,_susceptibility_to,_1; Hereditary_breast_ovarian_cancer_syndrome; Familial_cancer_of_breast |
| 2174981 | 13:32315355 A>G | BRCA2:675; ZAR1L:646799; LOC106721785:106721785 | Uncertain_significance | criteria_provided,_single_submitter | Hereditary_breast_ovarian_cancer_syndrome |
| 882070 | 13:32315487 G>T | BRCA2:675; LOC106721785:106721785 | Conflicting_classifications_of_pathogenicity | criteria_provided,_conflicting_classifications | Fanconi_anemia_complementation_group_D1; Breast-ovarian_cancer,_familial,_susceptibility_to,_2; Hereditary_cancer-predisposing_syndrome; not_provided; Hereditary_breast_ovarian_cancer_syndrome |
