# Genomic delivery — 24 November 2026

Continues PR #16 after 4c409726. Supersedes earlier statements that no real sample-genotype benchmark or multiallelic preprocessing exists. Original pipeline and 65 tests retained.

## Dataset acquisition and Paula's decision

**Zero diagnosis-labelled benign VCFs and zero diagnosis-labelled malignant VCFs acquired. The requested 5+5 patient-file deliverable remains unmet.** No ClinVar assertion or normal-tissue sample was relabelled as a patient diagnosis.

Live GDC TCGA-BRCA/VCF query: 15,234 entries, all controlled access. An unauthenticated file download returned HTTP 403. `VCF_ACCESS_AUDIT_2026-11-24.json` records the exact query, facets and tested URL. Official access documentation: https://docs.gdc.cancer.gov/Encyclopedia/pages/Variant_Call_Format/ . The benign candidate https://zenodo.org/records/5084116 exposes metadata PDF, Dataset.zip and clinical attributes XLSX; no VCF/sample-diagnosis mapping was verified, so it was not accepted. This establishes limitations of inspected sources, not universal unavailability.

Acquired public NIST GIAB CMRG v1.00: one HG002 germline benchmark sample, GRCh38, VCFv4.2, 231,237 bytes. SHA256 `80f18efa283d953cfc615d30dd01b1ff80debcc46f52042b942da783acd48da2`. Source URL, research-use context and null diagnosis/label are in `genomics/sources/giab_manifest.json`. This is **not a benign breast case**. Source: https://doi.org/10.18434/mds2-2475 . Existing ClinVar and GDC MAF sources remain unchanged.

**Requires Paula's approval:** a technical VCF benchmark plus separately identified ClinVar/TCGA evidence as an alternative to the diagnosed 5+5 case series. Other routes: institutionally authorized controlled-access acquisition or client-provided consented VCFs with diagnosis provenance. MAF is not a VCF replacement without approval. No approval is presumed or access control bypassed.

## Implemented engine

New `prepare_sample_vcf.py` delegates complex parsing and splitting to pysam 0.23.3 / bundled bcftools norm. Existing evidence engine is reused.

- Explicit sample selection is mandatory, verified against input samples and omitted from output identifiers. Multisample files can select exactly one sample; tumor/normal inference is not implemented.
- bcftools `norm -m -any` performs multiallelic and dependent-field remapping. Default overlap policy maps non-selected ALT GT to REF; this is disclosed. Per-allele calls cannot reconstruct compound original haplotypes. Preserve the original file/hash.
- Optional `--reference FASTA` performs REF checking (`--check-ref e`) and left alignment; records FASTA SHA256. Without it, normalization is explicitly `multiallelic_split_no_reference_validation`. **Real GRCh38 FASTA normalization remains unverified:** matching/mismatching reference behavior was tested on synthetic fixtures only.
- Existing input byte/line/provenance bounds are applied before HTSlib. Version mismatch and contradictory assembly claims reject; absent assembly headers do not independently establish build.
- Unsupported FORMAT fields and non-sequence/symbolic/star/missing alleles cause counted rejection. Input INFO is explicitly omitted from the derivative; clinical annotation comes only from reviewed catalogs. This is not generic SV/CNV/BND interpretation.
- Prepared-record budget defaults to 1,000, maximum 10,000. Overflow is counted as **not processed**, not biological filtering or benignity. Decomposition counts differ from original counts.

## Actual real-file results

| Stage | Count |
| --- | ---: |
| Original records parsed by pysam | 27,939 |
| Records after bcftools decomposition | 29,333 |
| Sequence records prepared/retained | 1,000 |
| Non-sequence/missing allele rejections, including star representations | 765 |
| Records beyond processing budget | 27,568 |
| Original biallelic coordinate/allele keys matched for GT comparison | 958 |
| GT agreements / disagreements | 958 / 0 |
| ClinVar matches in processed benchmark subset | 0 |

Full measurements: `GIAB_VALIDATION_2026-11-24.json`. All 1,000 processed GIAB records are unavailable in our tiny reviewed catalog. This does not imply benignity or absence of relevant variants elsewhere. Only 958 overlapping original biallelic records are compared, not all complex calls. Pysam and bundled bcftools share HTSlib: this checks interoperability/regression, **not independent algorithm correctness or biological accuracy**. No real-data reference-normalization agreement is claimed.

Existing real annotation tests still exercise ten ClinVar variants (5 benign, 3 likely pathogenic, 2 pathogenic), two VUS/conflict records (unresolved), and three somatic MAF rows (unmatched). They are not a clinically labelled patient cohort.

**Local tests:** 65 original tests passed with zero skips; eight new HTS tests passed with zero skips. Total 73. Seven new synthetic tests cover splitting, selection/reference-only sample, missing sample, matching/mismatching FASTA and budget accounting; one authentic-file test checks GIAB counts, GT comparison and wrapper JSON schema. No original test was removed. New Linux CI workflow repeats acquisition, frozen uv installation and HTS checks. Original CI remains enabled. New HTS Windows behavior is unverified.

## Output and integration

New wrapper `ankh.genomics.preprocessing.v1` has a JSON schema and includes original input provenance/hash, sample count (no identifier), input/decomposed/prepared/rejection counts, tool versions, reference/normalization status, warnings and nested unchanged `ankh.genomics.v1` evidence. Nested derived source has a selected-normalized accession/hash; wrapper retains actual input source. Evidence `original_variant` refers to the decomposed derivative; the original compound record must be audited in the source file. Malformed files fail rather than emit partial success.

Pass wrapper `genomics` to `build_report`, with imaging via `adapt_imaging_v1`. Existing unpaired status, false patient-specific confirmation and subtype `not_evaluable` remain. Inherited susceptibility, tumor mutation, diagnosed malignancy and assay-specific molecular subtype remain distinct. Patient/specimen/timepoint/laterality linkage and independent receptor/PAM50 evidence are prerequisites for later research concordance. No fused probability, patient linkage or subtype is inferred. Earlier TCIA metadata findings remain: 84 MR/PAM50 overlaps, one MG/PAM50 overlap, neither overlapping our existing MAF cases.

## Reproduction

From repository root, Linux Python 3.12:

```bash
uv sync --project genomics/runtime --frozen
uv run --project genomics/runtime python -m genomics.acquire_public_demo --out-dir data/genomics-real
uv run --project genomics/runtime python -m genomics.audit_paired_sources --data-dir data/genomics-real
uv run --project genomics/runtime python -m genomics.verify_giab --data-dir data/genomics-real
ANKH_PUBLIC_DEMO_DIR=data/genomics-real ANKH_PAIRED_SOURCE_DIR=data/genomics-real uv run --project genomics/runtime python -m unittest discover -s genomics/tests -v
ANKH_HTS_DATA=data/genomics-real uv run --project genomics/runtime python -m unittest discover -s genomics/hts_tests -v
```

Standard `.py` scripts, `genomics/runtime/pyproject.toml` and frozen `uv.lock` isolate optional HTS dependencies from imaging/unmerged packaging. Downloader emits HG002.vcf.gz; processor emits HG002.processing.json. Prior acquisition emits per-source annotation/provenance/report JSONs. Raw genomic data is not committed. Delivery bundle contains actual example input/output, source inventory, schemas and methodology.

## Explain it simply

“We now test a real sample VCF. HTSlib selects a sample and splits multiple alleles, then our existing filters and ClinVar lookup create evidence JSON. All 958 overlapping biallelic calls checked agreed. The output explicitly counts unsupported or unprocessed records. A supplied FASTA enables reference validation, but only synthetic references have been tested so far. We still lack five benign and five malignant patient VCFs. A pathogenic allele, a cancer diagnosis and a tumor subtype are different things.”

## Remaining priorities

1. Obtain client-approved diagnosed VCFs or approve the technical alternative; no 5+5 claim is currently justified.
2. Acquire matching authentic GRCh38 FASTA and benchmark indel normalization against an independently run reference tool; expand multiallelic AD/PL/GT agreement testing.
3. Implement separate SV/CNV/BND representation and evidence rules; retain explicit rejection until tested.
4. Expand reviewed condition-specific clinical evidence beyond twelve alleles. A lookup miss is not evidence of benignity.
5. Audit a matched mammography/genomic/independent-subtype cohort and define its endpoint; current imaging predicts malignancy, not subtype.

No clinical validation, genomic classifier, dashboard redesign, imaging-model change or merge occurred.

## Pinned-release availability repair

Fresh CI exposed HTTP 404 at the old rolling ClinVar URL. The exact 20261115 release was located in the official NCBI archive. Acquisition now retries only a dated official ClinVar 404 at archive_2.0/2026, with the same original SHA256 and publisher MD5 checks. No release, catalog fingerprint or label was substituted. A regression test covers the archive URL and checksums.
