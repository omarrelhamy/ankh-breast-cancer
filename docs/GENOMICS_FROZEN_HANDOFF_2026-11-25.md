# ANKH genomics: frozen integration handoff

Prepared 25 November for 26 November delivery. Continues PR #16 after 2ca3a3c; no dashboard rewrite, imaging-model change or merge. This is the current handoff; earlier dated reports retain historical results.

## Scientific method and sources

TCGA-BRCA was chosen as the original breast-cancer research cohort because it provides tumor genomics, specimen metadata and clinical research context. Its individual VCFs can expose potentially identifying sequence/germline information and are controlled: GDC documentation requires dbGaP-authorized access. The saved official query found 15,234 controlled VCF entries; an unauthenticated download returned 403. Open masked somatic MAFs are available, but are a distinct, germline/quality-masked format and remain on the separate MAF pathway.

ClinVar supplies externally sourced allele/condition/classification/review evidence; it is not a patient cohort. Our original ten-allele catalog and separate two-allele uncertainty catalog retain their pinned hashes and dated GRCh38 release. GIAB HG002 supplies an authentic germline sample VCF for technical acceptance, not a benign breast diagnosis. SEQC2 supplies a TNBC-derived cell-line consensus VCF, not diagnosed patient case files. None supplies a paired CBIS-DDSM patient.

Chosen processing: authenticated source metadata and SHA256 → bounded syntax/assembly validation → explicit sample/source-confidence selection → caller/quality filtering → sequence allele representation, with reference validation/left alignment when a matching FASTA is supplied → allele-exact reviewed ClinVar lookup → versioned evidence and integration JSON. Gene name alone cannot provide a classification. Uploaded INFO never becomes trusted clinical evidence. VUS, conflict and catalog misses remain unresolved. Standard Python modules and a frozen optional uv runtime preserve reproducibility.

## Closed acquisition audit: Paula's 5+5 requirement

**Outstanding: 0 verified diagnosed benign and 0 verified diagnosed malignant patient VCF files acquired.** Do not mark complete or substitute variant counts. The written client brief requires corresponding-case evidence and matching; Omar's explicit 5+5 case-file requirement governs this delivery even though the number is not in that brief's text.

| Source checked | Access/format/label finding | Acceptance decision |
| --- | --- | --- |
| Official TCGA-BRCA/GDC | Saved API receipt: all 15,234 VCFs controlled; actual download 403 | No bypass; three open masked somatic MAF rows remain research examples, not VCF substitutes |
| Benign-biopsy study / figshare 12191793 / SRA SRP219328 | Primary study examined benign tissue; “cases” developed cancer later. API attachments are CSV, TXT and XLSX, not VCF; SRA is raw sequencing | Neither malignant biopsy labels nor ready patient VCFs established; re-calling and FFPE QC would be separate work |
| GEO GSE235267, checked in final search | Six benign and six malignant phyllodes cases are described, but platform is lncRNA/mRNA microarray | A clinically relevant label does not make expression data VCF; not acquired as genomic case files |
| NCI PDMR sample 7061, checked in final search | Official page labels invasive breast carcinoma and PDX material. Public WES VCF endpoint responded with VCF bytes; bounded download exceeded 20,000,000 bytes and was discarded | No complete file/checksum claimed. PDX is a derived model, not a diagnosed benign comparator or paired primary-patient cohort; this promising separate source does not establish 5+5 |
| SEQC2 HCC1395/HCC1395BL | Authentic public consensus VCF acquired; tumor-derived and matched B-lymphocyte reference material | A cell line is not five independent patients; matched normal is not diagnosed benign breast lesion |
| GIAB / ClinVar / prior Zenodo benign-breast candidate | Technical germline sample, variant catalogs, and metadata/ZIP without verified VCF linkage respectively | No fabricated case labels or carrier status |

This closes the scoped search, not a claim that no public source anywhere could exist. Exact prior receipts are in VCF_ACCESS_AUDIT_2026-11-24.json and the source-by-source acceptance addendum. The alternative **technical VCF + ClinVar + separate TCGA-MAF demonstration requires Paula's approval** as a substitute for diagnosed 5+5 files; none is presumed. Institutionally approved controlled-access data or appropriately consented client files with verified diagnosis remain routes to satisfying the original requirement.

Final-search sources: https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE235267 ; https://pdmdb.cancer.gov/web/apex/f?p=101:7:0::NO:7:P7_SAMPLESEQNBR:7061 ; linked WES endpoint https://pdmdb.cancer.gov/pdm/562452~108-R~AL-KV7_AL-C02~v2.0.2.51.0~WES.vcf . Earlier sources and direct API evidence are preserved in the 24 November audit documents. GDC policy: https://docs.gdc.cancer.gov/Encyclopedia/pages/Variant_Call_Format/ . No source contact or access-control modification was made.

## SEQC2 FILTER policy: stable default, explicit adapter

Strict ordinary VCF ingestion continues to reject combined PASS;HighConf/PASS;MedConf. New `genomics.seqc2_policy.process(path, policy=..., catalog=...)` accepts only the registered exact SEQC2 bytes and explicitly selected policy:

| Policy | Input | Retained | Excluded |
| --- | ---: | ---: | ---: |
| high_only | 1,625 | 1,467 | 158 medium confidence |
| high_and_medium | 1,625 | 1,625 | 0 |

The producer documents confidence tiers and the reference call set; this justifies an explicit technical source policy rather than blanket removal of failing filters. Source: https://sites.google.com/view/seqc2/home/data-analysis/high-confidence-somatic-snv-and-indel-v1-2 ; primary publication https://pmc.ncbi.nlm.nih.gov/articles/PMC8532138/ . The scope is the pinned v1.2.1 indel consensus, not every SEQC2 file. No generic filter bypass is introduced.

Original per-variant FILTER is retained as `source_filter`. Canonical PASS in the derivative means acceptance under that selected source confidence policy, not clinical pathogenicity. Source INFO is disclosed as omitted; only reviewed catalogs annotate clinically. There are zero sample columns: no GT, patient identity or carrier state is invented. GRCh38 assembly and source bytes are checked. FASTA normalization is not claimed for this SEQC2 path. Size/record limits and unknown-policy/forged-source rejection remain explicit. Historical strict error JSON is preserved alongside newly supported opt-in outputs.

## Measured acceptance evidence

- Original 65 checks preserved; previous 11 HTS checks preserved; five new integration/source-policy checks added: **81 local tests passed, zero skips**. Compilation passed. New checks cover both real confidence policies, unregistered-source rejection, eight real workflow/schema outputs, assembly mismatch and stable identifiers/nonconfirmation.
- GIAB: prior 27,939 raw records / 29,333 decomposed; 1,000 bounded processed records; original explicit 765 nonsequence and 27,568 budget exclusions remain. 958/958 overlapping biallelic GT comparisons agree. This comparison shares HTSlib and is not independent clinical validation.
- Authentic hg38 chr1-prefix acceptance: prior 20/20 input REF, normalized REF, sequence-change equivalence and genotype checks remain. Python string invariants are independent of HTSlib, but only cover this prefix/subset, not complete GRCh38.
- Expected multiallelic GT/AD/PL projection test remains: non-selected ALT maps to REF under disclosed bcftools split semantics. No compound-haplotype or tumor copy-number inference is made.
- ClinVar: 5 benign, 3 likely pathogenic, 2 pathogenic; supplemental VUS and conflict both unresolved. These twelve source assertions are not twelve patients.
- TCGA MAF: three genuine somatic rows remain unavailable in the tiny reviewed ClinVar catalog; consequence is not a pathogenicity assertion. Their pathway is unchanged.
- New opt-in SEQC2 outputs retain 1,467 or 1,625 records, with source-policy warnings and unmatched clinical evidence. No tumor subtype is inferred from the cell-line material label.

Aggregate actual outcomes: `FINAL_INTEGRATION_ACCEPTANCE_2026-11-25.json`. Raw/source hashes, prior genotype and normalization metrics and strict errors remain in the existing manifests and acceptance reports. Catalog misses never establish benignity.

## Frozen developer contract

Use **`ankh.genomics.integration.v1`** as the one downstream envelope. JSON Schema: `genomics/schemas/integration.v1.schema.json`. It nests the unchanged `ankh.genomics.v1` clinical evidence and preserves original input provenance separately from derivative/preprocessing provenance.

Required fields: schema_version, input_source, reference_build, sample_context, processing, genomics, linkage_status, subtype_validation, patient_specific_confirmation, imaging, warnings. `sample_context` reports material type and whether retained sample calls exist; it omits identifiers. Detailed explicit sample selection/count is retained in processing where available. No retained call is not proof no sample was selected.

Each evidence variant includes build/chromosome/position/REF/ALT, a stable `normalized_variant_id` string, gene, classification/interpretation state, condition, review/source evidence, filter/quality data where available, normalization status and warnings. IDs describe the existing declared representation: preserved MAF indels without a reference anchor are not globally canonical normalized alleles. Clinical significance values remain benign, likely_benign, pathogenic, likely_pathogenic, uncertain_significance, conflicting or unavailable; unknown/VUS/conflict are unresolved. Source sample_type and distinct germline/somatic assertion fields remain separate.

Input to `genomics.integration.freeze(payload, imaging=None, model=None)` may be genomics.v1, preprocessing.v1 or seqc2-policy.v1. It validates the nested report and final JSON schema. Original/derived assembly mismatch and unsupported payload versions reject. It takes server-generated trusted pipeline results, **not client-authored clinical classifications**. JSON schema validation verifies shape, not source truth or sample identity. Preserve original uploaded bytes/provenance and use pipeline checks before freezing.

For FastAPI: keep existing upload and imaging routes. Call existing VCF/MAF pipeline for ordinary inputs, HTS preprocessing when sample selection/normalization is requested, or the opt-in pinned SEQC2 adapter. Pass its result to `freeze`; pass original imaging schema 1.0 plus explicit model identity if present. Return envelope and map ValueError/OSError to a controlled 4xx response. Handle file bounds before processing; no raw sample identifiers in logs. This library handoff does not implement or redesign the dashboard routes.

All unrelated data maintain `linkage_status=unpaired_demo`, `patient_specific_confirmation=false`, `subtype_validation.status=not_evaluable`, subtype null and false verified linkage. No combined malignancy probability field exists. Inherited susceptibility, somatic mutation, diagnosed malignancy and receptor/expression subtype are distinct. Later concordance needs verified patient/specimen/timepoint/laterality linkage, independent assay-specific labels and an appropriate subtype prediction task. The current imaging model is benign/malignant, not subtype prediction.

## Runnable acceptance and integration commands

From repository root on Linux/Python 3.12:

```bash
uv sync --project genomics/runtime --frozen
uv run --project genomics/runtime python -m genomics.acquire_public_demo --out-dir data/genomics-final
uv run --project genomics/runtime python -m genomics.audit_paired_sources --data-dir data/genomics-final
uv run --project genomics/runtime python -m genomics.verify_giab --data-dir data/genomics-final
uv run --project genomics/runtime python -m genomics.verify_reference_prefix --data-dir data/genomics-final
uv run --project genomics/runtime python -m genomics.verify_seqc2 --data-dir data/genomics-final
uv run --project genomics/runtime python -m genomics.final_acceptance --data-dir data/genomics-final
ANKH_PUBLIC_DEMO_DIR=data/genomics-final ANKH_PAIRED_SOURCE_DIR=data/genomics-final uv run --project genomics/runtime python -m unittest discover -s genomics/tests -v
ANKH_HTS_DATA=data/genomics-final uv run --project genomics/runtime python -m unittest discover -s genomics/hts_tests -v
```

Already frozen integration envelopes are output, not raw inputs. For normal operation use:

```bash
uv run --project genomics/runtime python -m genomics.integration --genomics data/genomics-final/HG002.processing.json --out data/GIAB.integration.json
```

Optionally add `--imaging existing-imaging.json --model VERIFIED_MODEL_ID`; imaging schema 1.0 remains unchanged. CLI outputs refuse overwriting an existing target. Acceptance utilities regenerate only their own research artifacts. Final_acceptance emits eight schema-validated examples: both SEQC2 policies, GIAB, reference20, ClinVar, uncertainty and both separate MAF sources. Artifact inventory and exact source manifests accompany them.

## Requirement disposition and Thursday explanation

| Requirement | Disposition |
| --- | --- |
| Authentic VCF and annotation workflow | Satisfied for documented supported technical inputs |
| Python scripts, frozen uv and evidence JSON | Satisfied |
| Real source/allele/genotype/reference acceptance | Satisfied within measured subsets; not clinical validation |
| TCGA original source and separate somatic pathway | Satisfied for open masked MAF; case VCF access blocked |
| Paula's diagnosed benign/malignant 5+5 VCFs | Outstanding; scoped audit closed, substitute requires approval |
| DA complex VCF | Partial: supported sequence alleles, sample selection, multiallelic splitting; arbitrary SV/CNV/BND/polyploid/gVCF and all FORMAT conventions unsupported |
| Imaging integration | Frozen library contract/examples supplied; actual FastAPI wiring is developer work |
| Patient-matched cancer/subtype verification | Not demonstrated; unpaired sources and current task cannot establish it |

Student explanation: “TCGA is our original breast-cancer genomics source, but individual VCF access needs authorization. We use its open somatic MAFs separately. ClinVar annotates exact alleles; GIAB tests real sample handling; SEQC2 tests somatic reference calls. Our software validates, filters and represents variants, attaches sourced evidence and outputs a schema-checked report. We measured technical consistency, not diagnostic accuracy. The software preserves uncertainty and cannot turn a pathogenic variant into a patient diagnosis or subtype. Five benign and five malignant patient VCFs remain a separate unmet data requirement.”
