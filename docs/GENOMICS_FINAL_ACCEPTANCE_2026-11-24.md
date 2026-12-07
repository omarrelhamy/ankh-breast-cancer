# Thursday genomic acceptance addendum — 24 November 2026

Continues a286f0c; supersedes the prior statement that authentic-reference normalization has not been tested. Existing engine, frozen uv environment, dashboard and imaging are preserved.

## Requirement and source-by-source label audit

Paula's 5 benign + 5 malignant **case-file** requirement is authoritative as stated by Omar. It must not be substituted with five benign and five pathogenic ClinVar alleles. The supplied Gradpr client brief requires corresponding-case genetics and cautions about matching; its text does not independently specify the 5+5 count. The DA additionally asks VCF, annotation, complex parsing and subtype cross-reference. This delivery still contains **zero verified diagnosed benign and zero verified diagnosed malignant patient VCF files**. No approval for changing that requirement is presumed.

| Source examined | Access/file evidence | Label validity and decision |
| --- | --- | --- |
| TCGA-BRCA/GDC | Prior live API receipt: 15,234 VCF entries, all controlled; unauthenticated download HTTP 403. Exact receipt in VCF_ACCESS_AUDIT_2026-11-24.json | Do not bypass access. Open somatic MAF examples remain a separate pathway, not renamed VCF |
| GIAB HG002 CMRG | Acquired one authentic sample VCF; pinned manifest and prior 27,939-record audit preserved | Germline technical benchmark; no benign or malignant breast diagnosis |
| SEQC2 HCC1395 | Newly acquired v1.2.1 indel consensus VCF from official NCBI release; 269,761 bytes, GRCh38, VCFv4.1; zero sample columns, 1,625 records | TNBC-derived cell-line reference, not five malignant patients. Matched HCC1395BL is a B-lymphocyte line, not a benign breast diagnosis. Paper explicitly limits generalization from the line |
| Benign-biopsy study, DOI 10.1038/s41523-020-0165-z | Read primary article and queried figshare article 12191793 API. Four supplied files: MutationNumber_MUC17.csv, predictionClass.txt, Supplementary data-NPJBCANCER-00456-R2-AccpetinPrinciple.xlsx, Zeng et al..xlsx; no VCF attachment | Tissue was benign at biopsy; “case” means subsequent breast cancer outcome. Labelling these biopsies malignant would be wrong. SRA SRP219328 contains raw sequencing, not acquired labelled VCFs; re-calling/FFPE QC would be a separate substantial workflow |
| Zenodo 5084116 benign-breast candidate | Previous API inspection found metadata PDF, ZIP and clinical XLSX, without verified VCF/sample diagnosis mapping | Not accepted as a VCF cohort; no fabricated labels |
| ClinVar | Original 10-allele and two uncertainty catalogs preserved | Variant collections, not patients. No sample diagnosis or carrier status inferred |

This audit establishes the inspected sources' access/format/label limitations, not universal impossibility of a public cohort. The existing TCIA metadata route remains 84 MRI/PAM50 and one mammography/PAM50 overlap; existing two MAF cases overlap neither. Cell-line or GIAB acquisitions do not create a linkage to CBIS-DDSM.

Primary sources inspected:
- https://pmc.ncbi.nlm.nih.gov/articles/PMC7293275/ (benign-biopsy design and data availability)
- https://api.figshare.com/v2/articles/12191793 (actual supplementary file listing)
- https://pmc.ncbi.nlm.nih.gov/articles/PMC8532138/ (SEQC2 cell lines, limits and official data access)
- https://ftp-trace.ncbi.nlm.nih.gov/ReferenceSamples/seqc/Somatic_Mutation_WG/release/v1.2.1/ (actual file listing and README)

## New real-reference normalization evidence

Acquired **authentic UCSC hg38 chr1 bases 0–1,030,387** using the documented sequence API. It is a chromosome prefix, not a complete GRCh38 reference and not a synthetic padded sequence. URL and exact FASTA/subset hashes are pinned in `genomics/sources/reference_prefix_manifest.json`.

Select the first 20 biallelic sequence records on chr1 from the existing GIAB VCF, preserving their header and lines. Run the existing adapter with that FASTA, which invokes bcftools REF checking and left alignment. Result: **20/20 retained**, normalization `reference_checked_left_aligned`.

Independent Python string parsing/checking, without using HTSlib to verify its own output, found:
- Input REF matches authentic sequence: **20/20**.
- Normalized REF matches sequence: **20/20**.
- Full reference-prefix haplotype after applying the original versus normalized ALT is identical: **20/20**.
- Input versus output genotype string: **20/20**.

These checks validate representation consistency for the acquired subset, not mutation calling accuracy, all indels, a whole genome or clinical labels. Normalization still uses HTSlib-backed bcftools; prior 958/958 comparison remains a shared-library regression check. The new Python REF/haplotype checks are independent invariants. Whole-genome and independently implemented multi-allelic normalization benchmarking remain gaps.

Reproduction: `uv run --project genomics/runtime python -m genomics.verify_reference_prefix --data-dir data/genomics-hts`, after the existing GIAB acquisition. It downloads only the exact pinned reference interval if absent, hashes it and derives/verifies the unchanged subset. Measured aggregate output: `REFERENCE_ACCEPTANCE_2026-11-24.json`; record-level output: HG002-real20.processing.json. Raw files remain outside Git.

## Multiallelic acceptance and authentic unsupported input

Added explicit expected-value regression for two-ALT diploid `GT=1/2`, `AD=10,4,6`, `PL=0,10,20,30,40,50`. Expected split outputs are GT `1/0` and `0/1`, AD `[10,4]` and `[10,6]`, PL `[0,10,20]` and `[0,30,50]`. All checks pass. This documents bcftools' default treatment of the non-selected ALT as REF; it must not be interpreted as absence of the other original allele. The fixture is synthetic, not evidence that real tumor genotype likelihoods are clinically calibrated. No new arbitrary complex genotype parser was written.

The acquired SEQC2 indel file provides a useful authentic rejection case. Pysam parses **1,625 records**, but ANKH rejects the whole file on its nonstandard combined FILTER value (`PASS;MedConf` in the first record). **Zero records are reported successfully processed**, and the error is saved as VCFError / Invalid FILTER value. We do not silently strip confidence tags, coerce the source to PASS, invent missing sample genotypes or turn the cell line into a diagnosed patient. Supporting this consensus requires a reviewed source-specific FILTER policy and site-only/assembly-URI handling. VCF syntax reading alone is not clinical interpretation.

`verify_seqc2.py` reacquires the pinned source, validates SHA256, counts records with pysam, runs the actual existing evidence pipeline and records its expected rejection. Source/hash/size/material label, reference and error are in `genomics/sources/seqc2_manifest.json`; report in `SEQC2_ACCEPTANCE_2026-11-24.json`. This is a somatic cell-line pathway and does not replace TCGA MAF handling. Research use follows the authors' publicly released benchmarking resource; cite the primary publication, with no patient-identification inference.

## Test and integration status

**76 local checks passed, zero skips:** 65 original checks, eight previously added HTS/archive checks, and three new acceptance checks (multiallelic expected AD/PL/GT projection, authentic reference-prefix invariants, authentic SEQC2 rejection). No original check was deleted. Compilation passed. The existing HTS CI workflow automatically discovers all 11 HTS checks; its real-data tests reacquire/hash the pinned reference and SEQC2 sources. Original cross-platform conservative-pipeline CI remains enabled.

Existing VCF → filtering → minimal normalization/optional reference-backed preprocessing → reviewed ClinVar annotation → evidence JSON architecture is retained. Prior authentic benign/pathogenic/VUS/conflicting/unmatched examples remain. New reference-normalized sample output has no invented pathogenic or breast-cancer match: catalog misses remain unavailable. The versioned preprocessing wrapper nests unchanged `ankh.genomics.v1` evidence, source/hash, filter outcomes, uncertainty and tool/reference status. Imaging adapter consumes nested evidence and preserves `unpaired_demo`, false patient-specific confirmation and subtype `not_evaluable`.

Clinical susceptibility, somatic mutation, diagnosed malignancy and molecular subtype remain separate. The actual genomic module is an evidence-processing system, not a trained genomic classifier. No patient-specific subtype validation is established. Later research concordance needs audited same-patient/specimen/timepoint/laterality linkage and independent assay-specific labels plus an appropriate prediction endpoint. No LLM or rule may invent these inputs.

## What to explain on Thursday

“We expanded real-file validation rather than changing our project. We now test normalization against an authentic hg38 reference interval and independently verify that the represented DNA change is preserved. We also acquired a real somatic breast-cancer cell-line VCF and documented why its confidence/filter convention is not yet supported. All 76 checks pass. We still do not have five diagnosed benign and five diagnosed malignant patient VCFs: neither a benign variant, a later-cancer outcome nor a matched normal cell line supplies that label.”

Remaining blockers: lawful diagnosed 5+5 case-labelled VCF acquisition; client approval before substituting benchmarks/MAFs; complete reference and broader independent normalization tests; reviewed SEQC2 source policy; SV/CNV/BND and complex genotype interpretation; broad condition-specific clinical evidence; verified imaging/genomics/subtype cohort. No dashboard redesign, model change, unauthorized merge or false clinical validation claim.
