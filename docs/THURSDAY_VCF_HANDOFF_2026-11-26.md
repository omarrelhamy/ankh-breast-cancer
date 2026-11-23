# Thursday VCF methodology handoff — 26 November 2026

Prepared and verified on 23 November for Thursday's discussion. Implementation baseline: PR #16, commit `301eef89dc165cb8cee01cfc22c54d62d7c7a869`. This handoff does not claim work was executed on a future date.

## What to say first

“We built a reproducible genomic evidence pipeline. It reads supported VCF or MAF inputs, checks their source and genome assembly, filters calls, and looks up exact alleles in a small verified ClinVar reference catalog. It outputs structured JSON with classifications, conditions, review status and uncertainty. We verified real public records and tested malformed inputs. We have not demonstrated that these variants confirm a patient's cancer or tumor subtype.”

## How this answers the original briefs

The supplied DA is more ambitious than the client meeting brief. We retain both requirements instead of treating the narrower brief as permission to declare the DA complete.

| Original requirement | Current evidence and remaining work |
| --- | --- |
| DA Section 01: combine 2D imaging and variants for subtype validation | Separate imaging/genomic contracts exist; patient-level subtype validation remains unfulfilled |
| DA Section 02: representative VCF and pre-annotated benchmarks | Pinned official ClinVar VCF and two uncertainty examples acquired; these are variant catalogs, not patient VCFs. Open TCGA-BRCA MAFs are a distinct somatic format |
| DA Section 02: mutation cross-reference engine and reporting | Provenance-gated annotation and independent evidence JSON implemented; clinical subtype inference is deliberately unavailable |
| DA Section 03: corresponding patient files, structural variants and subtype confirmation | Current files are unpaired; structural calls are unsupported; this acceptance gap remains explicit |
| DA Section 04: complex VCF parsing and unified prediction | A tested bounded subset is supported. Safe rejection is not completion of complex parsing. Unified clinical prediction and latency validation are not established |
| Paula's brief, pp. 1–3: investigate genetic support for malignancy predictions on corresponding cases | Evidence semantics and matching feasibility investigated. Direct verification requires genuinely matched cases and a defined endpoint |
| Paula's brief, pp. 5–6: explain methods, compare results, clarify verification | This handoff and the scientific methodology state what was tested, what verification means and where evidence is missing |

The DA's imaging accuracy, dashboard and container criteria are outside this genomic handoff. No dashboard changes or merging were performed.

## Vocabulary you should understand

- **VCF:** a table of DNA changes, sometimes with individual sample calls. A row is not automatically a diagnosed patient.
- **Assembly:** the reference genome coordinate system, such as GRCh38. Coordinates from different assemblies cannot be compared directly.
- **REF / ALT:** the reference sequence and alternative sequence at a position. The full allele must match; sharing a gene name is insufficient.
- **GT:** a sample's genotype. In a biallelic record, `0` means REF and `1` means ALT. `0/1` contains one of each; `1/1` contains ALT on both copies; `1` is haploid ALT. `/` is unphased; `|` preserves supplied phase. `.` means missing.
- **QUAL / DP / GQ:** site quality, sample depth and genotype quality. A ClinVar classification cannot substitute for these measurements.
- **FILTER:** the caller's filter result. `PASS` and `.` mean different things: the latter does not establish that filtering passed.
- **Annotation:** adding externally sourced information to an allele. It is a lookup, not a newly trained classifier.
- **VUS:** variant of uncertain significance. Neither benign nor pathogenic should be inferred.
- **MAF:** an annotated mutation table. It is not VCF, even if derived from VCF by the data provider.
- **PAM50:** an expression-based molecular classification. It is different from a benign/malignant image score and from inherited susceptibility.

## Our chosen scientific method

1. **Authenticate provenance.** Require provider, accession, source URL, release/version, assembly, format, access category, retrieval time and SHA256. Hashes identify the exact bytes; a user-supplied hash alone does not prove identity or clinical truth. Clinical annotation catalogs must also match our reviewed manifest.
2. **Parse the supported subset.** Read plain/gzip VCF 4.0–4.3 sequence variants. The high-level pipeline supports one sample with biallelic haploid/diploid GT and declared GT/DP/GQ/AD/PL/PS/FT fields. It validates supported field types/cardinalities. It rejects unsupported complex forms rather than silently dropping information. Use the separate adapter for MAF.
3. **Filter transparently.** Retain site PASS calls. Retain `.` only under the explicitly recorded research policy. Failed FILTER cannot be overridden. Complete ALT-containing sample calls can proceed; reference-only and incomplete calls are excluded. If FT is supplied it must pass. Optional QUAL/DP/GQ thresholds exclude missing or low metrics. Thresholds are configurable research choices, not validated clinical cutoffs. Demonstration catalogs have no sample GT/quality, so this does not establish carrier status.
4. **Represent the allele consistently.** Uppercase and minimally trim shared bases. Compare exact assembly/chromosome/position/REF/ALT. This does not validate REF against FASTA or left-align indels in repeats. Preserve MAF indels without inventing a VCF anchor.
5. **Attach reviewed evidence.** Match against the appropriate separately registered ClinVar catalog. Preserve gene, condition, review status, classification, source accession, origins and conflict detail. Keep germline classification, somatic oncogenicity and somatic clinical impact separate. Uploaded INFO does not supply trusted clinical classifications.
6. **Emit JSON and uncertainty.** Preserve unmatched/VUS/conflicting findings as unresolved. Record retained/excluded counts and filter policy. The report retains `unpaired_demo`, false patient-specific confirmation and `subtype_validation.status=not_evaluable`. Missing genomic evidence cannot lower an imaging score or establish benignity.

The main functions are `read_vcf`, `process_variants`, `ClinVarCatalog.lookup`, `adapt_imaging_v1` and `build_report`. The command-line acquisition, processing and audit tools exercise them without a dashboard or model training.

## Actual examples and results

| Example from pinned ClinVar GRCh38 release 20261115 | Observed result | What you may say |
| --- | --- | --- |
| BRCA2 Variation 209597, 13:32314943 A>G | Benign source classification; expert-panel review | This allele has a benign reference assertion; the catalog does not prove a patient's tumor is benign |
| BRCA1 Variation 55630, 17:43045711 G>C | Pathogenic source classification; expert-panel review | Source-reported susceptibility-related allele evidence; not a current cancer/subtype diagnosis |
| BRCA2 Variation 2174981, 13:32315355 A>G | VUS; single-submitter review; unresolved | Evidence is insufficient for a definitive classification |
| BRCA2 Variation 882070, 13:32315487 G>T | Conflicting classifications; unresolved | Preserve the conflict instead of selecting a convenient label |
| TP53 Variation 2431091, 17:7670658 T>A | Germline classification field pathogenic; separate somatic oncogenicity uncertain | Different assertion types cannot be merged into one pathogenicity score |

Original catalog: 10 retained variants = 5 benign + 3 likely pathogenic + 2 pathogenic. Supplemental catalog: two retained unresolved variants. Two GDC masked somatic MAFs contain three retained mutation rows; none matches the original ten-allele catalog, so clinical significance remains unavailable. These are not ten benign/malignant patients.

The uncertainty benchmark is evaluated using its separately registered catalog, not by pretending the original ten-allele catalog covers it. All twelve are SNV examples; they do not demonstrate complex-indel or structural annotation accuracy.

**Testing:** 65 tests, including nine real-data/schema/metadata tests. Existing genotype tests are synthetic. They cover phased/haploid/diploid calls, missing/reference-only calls, quality thresholds, missing metrics, invalid types/cardinalities/indices, FT, gzip, assembly/hash failures, exact versus reversed alleles, uncertainty and prevention of injected subtype-confirmation flags. The source-assertion tests check genes, conditions, review status, origins and classifications against pinned metadata. These are functional consistency checks, not clinical accuracy estimates or independent labels.

For schema shape, a retained VCF variant includes `chromosome`, `position`, `ref`, `alt`, `reference_build`, `gene`, `clinical_significance`, `condition`, `review_status`, `evidence_source`, `interpretation_status`, `warnings` and optional `quality`/`sample_call`. The envelope includes `schema_version=ankh.genomics.v1`, source provenance, variants, counts and filter policy. No sample identifier is emitted. The original imaging schema 1.0 is preserved.

## ClinVar versus TCGA-BRCA

| Source | Establishes | Does not establish |
| --- | --- | --- |
| ClinVar | Public submitted/aggregated allele assertions with condition and review context | Patient diagnosis, patient carrier status from a site-only catalog, or subtype |
| TCGA-BRCA masked somatic MAF | Provider-reported tumor mutation/consequence with source and assembly; germline/quality masking limits completeness | A germline diagnosis, oncogenicity from consequence alone, or subtype from mutation presence |
| TCIA/PAM50 metadata | A route to research links between images and independently labelled molecular data | Clinical validation of ANKH or an already acquired matched mammography/VCF cohort |

Susceptibility concerns inherited risk; somatic findings concern a tumor specimen; tumor subtype concerns independently measured tumor properties. Associations between these are research hypotheses, not interchangeable labels. Aggregate ClinVar conditions also do not replace condition-specific RCV/SCV review.

## Patient-matched feasibility and next week's logic

Our pinned TCIA metadata audit finds 91 imaged patients, 84 MR/PAM50 overlaps and one MG/PAM50 overlap. Neither existing MAF case overlaps these labelled imaging groups. This is metadata overlap, not acquired DICOM/VCF pairs. The parent collection may have different coverage; subset counts are not a complete census of all TCGA mammography. CBIS-DDSM and TCGA must not be linked by assumption.

For next week's integration, use these decision rules:

| Input situation | Permitted output |
| --- | --- |
| Unpaired image and variants | Independent evidence summary; subtype not evaluable |
| Same person, unverified tumor/specimen/timepoint | Linkage insufficient; no subtype concordance |
| Validated germline allele plus imaging | Separately attributed susceptibility evidence and imaging result; no confirmation of current malignancy |
| Validated tumor mutation plus imaging | Separately attributed somatic evidence; no subtype assignment from gene presence |
| Audited tumor linkage and independent receptor/PAM50 labels, but only benign/malignant imaging output | Report assay-labelled subtype separately; imaging subtype concordance still not evaluable |
| Audited linkage, independent assay-specific labels and a separately validated subtype predictor | Research concordance/conflict analysis under a predefined patient-isolated evaluation protocol; no automatic clinical confirmation |

PAM50 and receptor-defined groups must stay separately named. Absence, uncertainty and conflicting evidence are explicit states. LLM text must summarize the structured evidence and cannot create linkage, a subtype, or a fused probability. Matching two filenames is not identity verification.

## Prioritized remaining work

1. **Reference-aware validation and a real sample-call benchmark.** Acquire a lawful sample VCF with provenance and quality/genotype metadata; validate supported results against a mature VCF tool and reference FASTA. Current authentic catalogs cannot validate sample genotyping. This is the immediate scientific credibility gap.
2. **Multiallelic/multisample support with a mature parser.** Preserve original records; define explicit sample selection/tumor-normal context; test allele-index and Number A/R/G remapping before annotation. Never split ALT strings without remapping the dependent fields. Add independent tool comparisons and known expected results.
3. **Structural variant/CNV/BND handling.** The DA explicitly requires structural-variant cross-reference and complex parsing. Develop a separate representation and evidence policy; successful syntax parsing alone cannot establish biological interpretation. Continue explicit rejection until implemented and tested.
4. **Broader annotation.** Reference-backed normalization, generic INFO validation, reviewed catalog expansion, transcript consequences and condition-specific evidence. No automatic liftover or clinical claims from a twelve-allele catalog.
5. **Paired cohort and endpoint.** Audit actual mammograms, tumor/sample identity, laterality, timing, receptor/expression labels and access. A single metadata-linked MG case cannot support a performance study. A malignancy predictor is not a subtype predictor. Define the endpoint with the supervisor/client before claiming verification performance.

Other unsupported inputs include gVCF blocks, `*` alleles, polyploid/mixed-phasing calls, arbitrary FORMAT fields, BCF and VCF 4.4/4.5. Limits remain 20 MB and 10,000 records. Safe rejection preserves evidence integrity but does not satisfy the DA complex-VCF criterion. No genomic classifier is justified by the current unlabelled/unpaired inputs. The meaning of five benign/five malignant cases also requires a client decision; variant assertions are not diagnosed patient cases.

## Source documents and reproducible evidence

- Supplied DA: `da1-breast-cancer-detection 2.pdf`, Sections 01–04. SHA256 `3d984c3e95b95cd025d06d8bb629c8cda54311becf170fcb0f5e50098bb8965b`.
- Supplied client meeting brief: `Gradpr.pdf`, pp. 1–6. SHA256 `ffc77e2acaf0846ca6775e477b974680c6b5b9ddf7acd070215f915721cd4a0c`.
- [Scientific methodology, twelve exact allele assertions and authoritative source links](GENOMICS_VALIDATION_2026-11-23.md).
- [Source manifest, exact download URLs, releases and hashes](../genomics/sources/public_demo_manifest.json).
- [Aggregate paired-source audit](GENOMICS_PAIRED_SOURCE_AUDIT_2026-11-23.json).
- [Implemented pipeline](../genomics/pipeline.py), [VCF reader](../genomics/vcf_reader.py), [tests](../genomics/tests), [interface contract](INTEGRATION_CONTRACT_V1.md).
- Existing baseline CI: https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/45213118871 (six jobs passed).

Reproduction commands are in the scientific methodology. Fresh Thursday-handoff verification results are recorded in the PR conversation; distinguish the code commit tested from this subsequent documentation commit.

## Short defense answers

**Did we train a genetic model?** No. This is a deterministic parsing, filtering and evidence-annotation pipeline. We do not have suitable labelled data for a defensible genomic classifier.

**Does a pathogenic variant prove cancer?** No. A reference assertion, a verified sample call and a tumor diagnosis answer different questions.

**Why not combine the probabilities now?** There is no calibrated genomic probability, audited paired cohort or shared prediction endpoint. Multiplication or averaging would have no validated interpretation.

**What is ready for Thursday?** Reproducible real-source evidence processing, supported-call tests, JSON reporting, documented uncertainty, paired-data feasibility findings and a method that can be explained and defended.

**What is not finished?** Full complex VCF support and patient-level malignancy/subtype verification. These remain requirements, not claimed achievements.
