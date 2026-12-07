# ANKH genomic research module

> Run commands from the repository root with `src` on the import path: `export PYTHONPATH=src` (Windows PowerShell: `$env:PYTHONPATH='src'`). See the [root README](../../README.md).

Independent variant evidence for the dashboard. No patient diagnosis, tumor subtype prediction, gene-presence cancer test, or matched mammogram/genome validation.

## Reproduce the genuine public demonstration

Python 3.11/3.12, standard library for processing; `jsonschema==4.23.0` only for schema acceptance tests.

```bash
python -m pip install jsonschema==4.23.0
python -m genomics.acquire_public_demo --out-dir data/genomics-public
python -m genomics.audit_paired_sources --data-dir data/genomics-public
ANKH_PUBLIC_DEMO_DIR=data/genomics-public ANKH_PAIRED_SOURCE_DIR=data/genomics-public python -m unittest discover -s tests/genomics -v
```

PowerShell: set `$env:ANKH_PUBLIC_DEMO_DIR = 'data/genomics-public'` before the unittest command. Offline regression tests: run the unittest command without that variable; public tests report explicit skips.

Acquisition downloads the pinned NCBI ClinVar GRCh38 release (~193 MiB), verifies SHA256 and publisher MD5, extracts ten unchanged demonstration lines plus a separate two-record VUS/conflict benchmark by Variation ID, verifies both subset SHA256s, downloads two small **open** GDC TCGA-BRCA masked somatic MAFs, and emits provenance, genomic JSON, two-stream research JSON, readable summaries and `verification.json`. It checks existing download hashes rather than trusting cached bytes. External availability is required on first acquisition. A changed/missing release fails explicitly; never silently substitutes a newer release.

The source manifest contains reference accession/interpretation metadata and hashes only. Raw source VCF/MAF files and generated reports stay outside source control. No TCGA sample barcodes are copied into the manifest or dashboard JSON. The low-level MAF parser preserves sample identifiers in memory for caller-controlled research, so do not publish its raw CLI output.

## Process a local research input

```bash
python -m genomics.pipeline data/genomics-public/clinvar_demo.vcf \
  --format VCF --provenance data/genomics-public/clinvar_demo.provenance.json \
  --catalog data/genomics-public/clinvar_demo.vcf \
  --catalog-provenance data/genomics-public/clinvar_demo.provenance.json \
  --allow-unfiltered --out data/local.genomics.json --summary data/local.summary.txt
```

Supply provenance fields from `sources/public_demo_manifest.json`: provider, source_accession, download_url, version, format_version, reference_build, sha256 (bytes of input), retrieved_at, access, file_format, sample_type. Extracts retain original download URL/hash and derivation. Missing provenance/hash/assembly is rejected by the high-level pipeline. Parser-only functions are syntax readers and do not attest provenance or interpret uploaded INFO.

`FILTER=PASS` is retained by default; failed filters are excluded. `.`/absent FILTER is retained only with explicit `--allow-unfiltered`, with a warning per variant. This option is used for ClinVar reference entries and open masked MAFs lacking FILTER, not as a claim that the caller passed them. Optional `--genes BRCA1 BRCA2 TP53` filters only reliably sourced gene names; it does not infer pathogenicity. Optional integer `--min-qual`, `--min-dp`, `--min-gq` thresholds exclude missing/low metrics. Reference-only/partial/no-call genotypes are excluded; present FT must be PASS. These are configurable research policies, not validated clinical cutoffs. Empty results include input/retained/excluded counts.

## Supported and rejected inputs

| Input | Behavior |
| --- | --- |
| UTF-8 VCF 4.0–4.3, single-ALT small variants | Strict 8-column parsing, metadata retained |
| gzip/BGZF VCF or MAF | Magic detection; 20 MB compressed and decompressed parsing limits, 1 MB line and 10,000 record limits |
| Single-sample biallelic VCF | High-level pipeline enables haploid/diploid GT; declared GT/DP/GQ/AD/PL/PS/FT only; no sample IDs in output. Low-level reader requires `allow_samples=True`. |
| Multisample/polyploid/multiallelic calls, symbolic SV/BND/star alleles, gVCF, BCF | Explicit rejection; complex VCF acceptance remains incomplete |
| MAF SNP/DNP/TNP/ONP | Validate allele lengths, type, coordinates, source assembly |
| MAF INS/DEL with dash alleles | Preserve original MAF representation; no invented VCF anchor or ClinVar match |
| Chromosome aliases | `chr1`→`1`, `chrM`→`MT`; other contigs rejected in high-level pipeline |
| Normalization | Uppercase + minimal prefix/suffix trimming, preserving originals; no reference validation, repeat left alignment, liftover, or HGVS/transcript mapping |
| Clinical evidence | Offline allele-exact (assembly, chromosome, position, REF, ALT) lookup against verified local ClinVar catalog |
| Unknown / VUS / conflict | Unresolved; never reclassified benign or malignant |

Mixed/unsupported ClinVar classifications remain conservatively unresolved, with the original label retained. `CLNSIGCONF` takes precedence as conflicting. Condition, review status, SCV/allele IDs, origin and provenance are retained. CLNSIG is a **germline classification** field even when a record's observed origin includes somatic. ONC and SCI evidence remain separate raw assertions, not a merged score. A germline classification found for a somatic allele is labeled as reference context, not somatic oncogenicity.

## Dashboard handoff

`process_variants(...)` returns `ankh.genomics.v1`, validated structurally by `schemas/genomics.v1.schema.json` in acceptance tests. `build_report(imaging, genomic)` validates evidence provenance and wraps independent streams in the existing `ankh.research.v0.1` contract. `adapt_imaging_v1(original, model=...)` adapts imaging schema 1.0, retains the original unchanged and validates lesion scores/counts/boxes. No detection produces a warning without inventing a benign probability. No model imports or imaging changes are required.

The combined report always emits `linkage_status: unpaired_demo` and `patient_specific_confirmation: false`; either stream can be absent. This is a library/CLI module, not an implemented REST service or dashboard. Connect its functions to the planned API in issue #19. Source/version manifest, exact reproduction results and remaining client decisions: [execution record](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/GENOMICS_EXECUTION_2026-11-22.md).

Clinical annotation trusts only the catalog fingerprint and source identity registered in the reviewed source manifest. An uploaded file with a forged ClinVar URL/provider and self-declared hash cannot become a trusted catalog. Adding a reference release requires reviewing and versioning its manifest before use. Input provenance for a research file is attribution, not proof of sample identity or patient matching.


## Validation update — 23 November 2026

Full local suite: **65 tests passed**, including nine authentic-data/schema/paired-metadata tests. Original 49 tests preserved. Reports now include `subtype_validation.status=not_evaluable` and explicit reason codes. [Methodology, allele evidence, actual paired metadata and exact unresolved DA gaps](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/GENOMICS_VALIDATION_2026-11-23.md). The 91-patient TCIA subset has 84 MR/PAM50 overlaps and one MG/PAM50 overlap; current two MAF cases overlap neither. No patient-level subtype confirmation is established.

## Academic navigation

[Genomic research and validation in the academic catalog](../../docs/academic/DELIVERABLES_BY_TOPIC.md#bioinformatics-and-vcf-interpretation). Existing implementation, sources and evidence are preserved; no new clinical dataset search was performed.
