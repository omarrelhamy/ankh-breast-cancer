# ANKH — Genomic variant methodology and accelerated delivery plan

**Implementation update:** See [verified genomic execution](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/GENOMICS_EXECUTION_2026-11-22.md) and [current module usage](../../src/genomics/README.md). The sections below preserve the morning planning baseline; implementation status and real access claims are superseded by the execution record.

**Date:** 22 November 2026. **Stage:** scoped educational research prototype; candidate data sources verified by public documentation; no project genomic sample or real patient linkage verified. See [genomic issue #6](https://github.com/omarrelhamy/ankh-breast-cancer/issues/6).

## Rationale and scientific scope

The client asked for imaging malignancy prediction followed by mutation-based evidence. Our completed CBIS-DDSM mammogram cohort and TCGA-BRCA genome cohort have **no proven matching patient/sample IDs**. Consequently the planned application must display imaging and genomic **independent evidence channels**. Demonstration with unpaired examples can validate file processing and user-interface integration, **not** show molecular confirmation, tumor subtype verification, or clinical diagnostic accuracy.

A person's germline susceptibility variant can be associated with *future cancer risk*, not proof that a currently imaged lesion is malignant. Tumor-derived somatic mutation calls and clinical pathogenicity classifications have different interpretation frameworks. Do not call a ClinVar benign variant a benign-tumor patient.

## Data strategy (use the least restricted lawful source)

1. **ClinVar (NCBI) GRCh38 VCF** for training/test examples of *variant-level* benign/likely benign, uncertain, and pathogenic/likely pathogenic classifications. Preserve condition, accession, review status, evidence and last checked date. Do not infer patient diagnosis from CLNSIG; prefer robust-reviewed entries when curating examples. Official downloads: https://www.ncbi.nlm.nih.gov/clinvar/docs/downloads/ and https://www.ncbi.nlm.nih.gov/clinvar/docs/review_status/
2. **NCI GDC TCGA-BRCA open masked somatic MAF** for genuine tumor-mutation research examples with provenance. MAF is *not VCF*, and masked open MAF can omit some calls. It requires a separate adapter; do not convert/rename it without tracking lost metadata. https://docs.gdc.cancer.gov/Data/File_Formats/MAF_Format/ and https://docs.gdc.cancer.gov/Data_Portal/Users_Guide/cohortMAF/
3. **Case-level GDC VCF** may require controlled research approval; do not put GDC controlled files in GitHub or rely on obtaining them before graduation. https://gdc.cancer.gov/access-data/data-access-processes-and-tools

Before selecting the example count, confirm with Paula whether “five benign and five malignant” refers to patients with tissue-confirmed diagnoses (not obtainable from ClinVar variant CLNSIG), variants with benign vs pathogenic classifications, or synthetic UI demonstration fixtures.

## Simple beginner explanation

A **VCF** is a structured text file listing differences between a reference genome and a sample's DNA. Columns identify CHROM (chromosome), POS (position), REF (reference allele), ALT (observed alternate allele), QUAL/FILTER (caller quality metadata), and INFO (metadata). VCF alone does **not** say cancer/benign.

A **MAF** is a separate tabular format often used to summarize somatic mutation calls across cancer samples. It is useful for TCGA research, but not interchangeable with VCF.

## Proposed analysis workflow

```text
Research VCF or MAF (record source/access/assembly)
    -> strict syntax + sample metadata check
    -> parse variants and quality/filter status
    -> map accurately to genes/coordinates and annotation source
    -> evidence lookup (ClinVar with condition + review status)
    -> classify evidence status: pathogenic, likely pathogenic,
       uncertain, likely benign, benign, conflicting, unavailable
    -> show variant-level provenance and limitations in JSON/report

Existing mammogram JSON ----------------------+
                                             |
Independent genomic variant JSON -------------+-> dashboard/report
                                                  [NO CLAIM OF PAIRED CONFIRMATION]
```

**Never use simple gene presence as a positive cancer test.** A BRCA1, BRCA2, or TP53 variant is only interpretable with the actual allele, genome assembly, source, sample type (germline/somatic), clinical condition, quality and relevant evidence. Preserve unknown/conflicting findings as unknown.

## Initial parser foundation (current draft branch)

- `genomics/vcf_reader.py` is a small, standard-library, **plain-text VCF 4.x educational parser** for single-ALT SNVs/small indels. It returns structured fields, not a clinical conclusion.
- Explicitly rejects missing headers, malformed positions, multiallelic records and symbolic structural variants; sets a small-file record/byte budget. It does not do genotype interpretation, ClinVar matching, MAF handling, or clinical validation.
- `genomics/tests/test_vcf_reader.py` contains six synthetic-file unit tests. A local standard-library unittest run passed all six on 22 Nov before upload; a fresh GitHub CI/real-VCF test is still required.
- Example run from repository root: `python -m unittest discover -s genomics/tests -v` and `python -m genomics.vcf_reader path/to/research_example.vcf`.
- Never include identifying sample VCFs in the repository; keep controlled data out of public artifacts and logs.

## Minimum schema for downstream JSON

- `source`: archive, file accession/URL, download date, genome assembly, access category, hash, original format.
- `sample`: internal pseudonym, sample type (germline/tumor/unknown), clinical diagnosis independently evidenced or *unknown*.
- `variants[]`: chromosome, position, REF, ALT, gene if reliably annotated, caller FILTER, classification if sourced, condition, review status, annotation provenance, warnings.
- `interpretation`: evidence summary and uncertainty; **not** a binary proof of malignant disease.
- `imaging`: original unchanged imaging output and model version in separate block; `linkage_status: "unpaired_demo"` by default.

## Milestones and acceptance criteria

| Date | Task | Done only when |
| --- | --- | --- |
| 22–23 Nov | Verify official data format/access, prepare provenance sheet | Source URLs, permitted access, build and download paths documented |
| 24–26 Nov | Curate a verified educational set (meaning of 5+5 agreed) | Every example has record ID, gene/variant, provenance, classification type and caveat |
| 27 Nov–1 Dec | Robust VCF parser, add MAF adapter if necessary | Good/invalid file tests, stable schema and no undetected unsupported calls |
| 2–5 Dec | Interpretation rules and traceable evidence | Reproducible, source-supported classification and explicit unresolved states |
| 6–10 Dec | Imaging + genomics interface and dashboard/report | Two independent outputs visible; upload/error handling, no fabricated patient match |
| 11–13 Dec | Demo, tests, documentation | Ten agreed examples, screenshot/demo, source index, limitations and complete handoff |

## Supervisor/client approval gates

- Confirm whether an F1 target refers to crop or complete pipeline (independent from genomic milestones).
- Confirm variant-level demo classification versus patient-level benign/malignant requirement.
- Confirm use of public TCGA-BRCA MAF vs controlled-access VCF and whether output needs only a transparent structured report or an LLM summary.
- Confirm no matched patient interpretation is expected without matched patient data.

This method is intentionally software-demonstrable and research-grounded, not clinically validated.
