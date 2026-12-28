# Final genomic and application integration — 28 November 2026

Continues draft PR #22 (dashboard) and incorporates PR #16 at `672d329`.
No main merge. Source specification read: `da1-breast-cancer-detection 2.pdf`,
the available project copy. Features requesting subtype confirmation are
implemented as explicit `not_evaluable` where paired tumor/subtype evidence is
absent, in accordance with the user's scientific constraints.

## Delivered

- Existing ClinVar, TCGA-BRCA, GIAB, SEQC2, VCF/MAF and HTS implementations reused.
  Existing source audit and frozen handoff preserved; no dataset rebuild.
- Opt-in bounded multi-ALT parsing, original single-sample haploid/diploid calls,
  allele-index-aware filtering and original AD/PL cardinalities. Compressed input,
  quality/filter rules and allele-exact clinical annotation preserved.
- Symbolic interval SVs and breakends parsed as unresolved observations. No inferred
  dosage, SV pathogenicity, breakpoint validation or molecular subtype.
- Dashboard import revalidates `ankh.genomics.integration.v1` and preserves genotype
  and quality fields. Both reviewed ClinVar catalogs are supported.
- `ankh.multimodal.v1` JSON schema and `/api/schema`, compatible frozen imaging 1.0
  adapter, optional validated segmentation polygons and explicit missing status.
- Deterministic evidence comparison: separate imaging status and genomic class
  counts, unresolved conflict counts, missing streams and unverified pairing.
  Combined probability remains null; subtype confirmation remains false.
- `/api/analyze` processes mammogram and VCF/MAF together, using existing vision
  inference when server-mounted checkpoints are configured. Both checkpoint hashes
  checked; temporary uploads removed on success/failure, names/paths stripped.
- Existing dashboard styling retained; joint-upload form, optional polygon import,
  overlays, research narrative and HTML/JSON exports connected.
- Optional constrained LLM synthesis orders approved evidence sentences; no raw
  images, alleles, identifiers or user-supplied text sent to the provider. Invalid
  output, provider failure or missing configuration uses deterministic fallback.
- Bounded ingress/concurrency/body/decompression/pixel budgets, no access logging,
  no-store responses, host/origin checks and optional server access token.
- Local-only, nonroot, read-only container configuration and container CI smoke test.

## Measured local checks

| Check | Actual outcome |
| --- | --- |
| Existing genomic suite with pinned public sources and TCIA metadata | 65 passed, zero skipped |
| Existing HTS/source/integration suite with archived authentic data | 16 passed, zero skipped |
| Dashboard API/integration suite | 37 passed, zero skipped |
| Python compilation, JS syntax and whitespace checks | Passed |
| Real Chromium desktop/mobile workflow | Blocked locally: executable wrapper points to missing binary; Playwright download returned HTTP 403 |
| Container build/runtime | Blocked locally: Docker unavailable; CI job added |
| Real checkpoint inference | Not run: checkpoint files not supplied in this environment |
| Live LLM provider | Not run: provider credentials not supplied; approved-output/rejected-output fallback tested with mocked HTTP |

Total: **118 local tests passed**, zero skips across the three configured suites.
Real source checks use pinned SHA256 manifests. Archived examples came from
`ANKH_Genomics_Final_2026-11-25.zip`, SHA256
`136e1d77c87275ef98478f219f7dd13d2a7309915e1b773c874ae3990d531386`;
TCGA MAF inputs were reacquired from the already registered official GDC URLs
and verified against their existing checksums. No raw data is committed.

The seven archived-envelope checks cover ClinVar, uncertainty/conflict catalog,
GIAB, real-reference20, SEQC2 high-only, and both separate TCGA sources. Existing
HTS tests also cover both SEQC2 policies. Joint endpoint testing uses authentic
ClinVar variant records plus an explicitly synthetic imaging stub. Temporary-file
cleanup is verified on success and processor failure. These tests establish
software behavior, not model accuracy or clinical validation.

## Remaining external requirements

- Five benign-classified variants and five pathogenic/likely-pathogenic variants
  are authentic ClinVar evidence (5 benign, 3 likely pathogenic, 2 pathogenic).
  They are not ten clinically diagnosed patients.
- Zero verified diagnosed-benign and zero verified diagnosed-malignant patient
  VCFs acquired; existing legal-access/source audits remain authoritative.
  Controlled-access patient files require authorized access. Healthy benchmarks,
  cell lines, catalog sites and TCGA MAF rows are not substituted for this cohort.
- No verified mammogram/genomic patient pairing, subtype assay, combined clinical
  validation or derived combined malignancy metric exists.
- A segmentation model/output is not available. Supplied polygons can be consumed;
  absence remains explicit and bounding boxes are not relabelled as masks.
- Multisample selection, polyploid/gVCF, broader SV annotation and reference-aware
  biological validation remain outside the bounded upload parser. The existing
  offline HTS adapter remains available for explicit sample selection and
  reference-aware small-variant preprocessing.
- Deployment needs operator-mounted selected checkpoints, catalog data, optional
  LLM configuration and an actual host/runtime. Default compose serves localhost.
  The imaging adapter uses existing pipeline defaults; it does not certify newer
  imaging-branch research settings or the separate M3 evaluator configuration.

CI status and the exact resulting commit are reported in the PR. Nothing merged.
