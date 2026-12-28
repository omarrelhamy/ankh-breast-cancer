# ANKH dashboard

> **Current state (13 Dec 2026).** The dashboard runs real inference with the final
> imaging system (release `imaging-v1.0`: 1536 px mass detector + calcification tile
> detector + three-class EfficientNet-B4, threshold 0.1976). Weights are not in the
> repository; get them with `python -m vision.download_weights` (hashes checked).
> The sections below are the November history and still describe the API and limits,
> but their notes about "no real model inference" or missing weights are out of date.

## Run with the final weights

From the repository root, after the setup in the [root README](../../README.md):

```bash
export PYTHONPATH=src                                   # PowerShell: $env:PYTHONPATH='src'
uv run --no-sync python -m vision.download_weights      # local/models/, ~115 MB
uv run --no-sync python -m genomics.acquire_public_demo --out-dir local/genomics-public
uv run --no-sync python -m dashboard.supervisor_demo prepare --genomics-dir local/genomics-public --models-dir local/models --out local/demo-models
uv run --no-sync python -m dashboard.supervisor_demo serve --out local/demo-models --port 8000
```

Open <http://127.0.0.1:8000> and upload one of the CBIS-DDSM samples in
[docs/demo/](../../docs/demo/). Imaging only (no genomics download):
set `ANKH_IMAGING_CONFIG` to a copy of `configs/imaging-release.json` whose three
`path` values point to the downloaded files, then run
`uv run --no-sync python -m uvicorn dashboard.app:app --host 127.0.0.1 --port 8000`.
On a 4-core CPU one full-field mammogram takes about 8 to 22 s (the first upload also
loads the models and can take about a minute).

## How to use the dashboard (December 2026 version)

On Windows, from the repository folder:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1
```

The browser opens by itself once the server answers. The AI models load in the
background (about a minute); the top bar shows **Imaging models: ready** when done.

1. **Mammogram:** pick a sample (CBIS-DDSM test images) or *Upload my own file…* (PNG/JPEG,
   up to 20 MB and 40 megapixels; 16-bit PNGs are scaled to 8-bit, not clipped).
2. **Genome (optional):** pick a sample VCF or upload your own `.vcf` / `.vcf.gz`. No
   provenance JSON is needed: the record is filled from the file and marked
   "local upload, no source URL". The header must contain `##reference=GRCh38` (or GRCh37).
   By default only `PASS` records are kept; *Options* has a switch for files without FILTER.
3. Press **Analyze case**. Both files go to `POST /api/analyze` in one request and are
   processed at the same time. The page shows a progress box with a timer.

Results are two separate panels (Mammogram AI, Genomic variants), a plain summary and
PDF/HTML/JSON report downloads (the PDF is A4, English or Arabic, fonts embedded). The image and the VCF are unpaired by design, so no
combined score is produced. Saved prediction JSON, provenance-file uploads, MAF files
and the synthetic demonstration are under **Advanced tools**.

If the ClinVar download fails (no internet), `run_demo.ps1` warns and still starts the
dashboard with imaging only; run the script again later to add genomics.

The page is in English with an **العربية** switch (right-to-left; `?lang=ar` in the URL).
Every result starts with one plain sentence; the technical numbers (F1, AUC, recall,
precision, confidence intervals) sit under *Technical numbers and what they mean*.

**Sample mammograms open instantly.** For the three CBIS-DDSM samples the page shows the
real output that the frozen imaging-v1.0 system produced on 14 December 2026
(`docs/demo/results/*.json`). Tick *Run the AI live on sample cases* to run the models again; uploads always run live.
For sample cases the viewer also shows the known CBIS-DDSM diagnosis, a dashed outline of
the true lesion, and whether the AI was right, missed the cancer or raised a false alarm.

## Public demo on Vercel

The repository targets Python 3.11 and CUDA torch, which Vercel does not run, so the
deploy is a generated folder (`scripts/build_vercel_bundle.py`, templates in
`deploy/vercel/`). It has code, the three public sample images, their saved results and
the pinned public ClinVar demo subset. It has **no model weights**: the deployed app
downloads the imaging-v1.0 release files into `/tmp` on the first live analysis and
checks their SHA-256 hashes. Uploads are processed in memory and temporary files and not kept.

One-time setup (about 5 minutes):

1. Create a free account at vercel.com (sign in with GitHub).
2. Vercel > Account Settings > Tokens > Create. Copy the token.
3. GitHub repository > Settings > Secrets and variables > Actions > New repository
   secret. Name `VERCEL_TOKEN`, value = the token.
4. GitHub > Actions > **Deploy public demo to Vercel** > Run workflow. The run summary
   prints the public URL.

Limits on the free (Hobby) plan: uploads up to 4.4 MB (Vercel request limit 4.5 MB), so
large mammograms must be saved as JPEG first; the first live analysis after a quiet
period takes about 30-60 s (weights download and model load), later ones about 10-20 s.
Tested in the sandbox: the generated bundle served the page, downloaded and verified the
three weight files, and gave the same malignant_calc result (0.1276) as the local system.
Not tested from here: an actual Vercel deployment (no Vercel account in the sandbox).

## History: supervisor integration — 28 November 2026

> Run commands from the repository root with `src` on the import path: `export PYTHONPATH=src` (Windows PowerShell: `$env:PYTHONPATH='src'`). See the [root README](../../README.md).

The [meeting instructions](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/DEMO_2026-11-29.md) supersede historical setup
limitations below. The selected original checkpoints are now hash-verified and
connected through `src/dashboard/inference.py`, using the explicit
[release configuration](../../configs/imaging-release.example.json). A real-weight
simultaneous upload check passed on a clearly labelled synthetic image and
authentic ClinVar evidence, including HTML/JSON exports. Generic pipeline defaults
remain unchanged in the imaging branch's source. Segmentation is still untrained; live LLM
credentials and patient-paired clinical validation remain absent.

## Preserved implementation and original handoff

# ANKH independent-evidence dashboard

FastAPI backend + plain HTML/CSS/JavaScript. No React, database, model runtime, LLM service or deployment infrastructure. Based on draft PR #16 at `a7d673bd5b99c5fbebc2fcdeee3eced4509194ec`; the completed genomic modules and imaging models are unchanged. Integration PR targets `feat/genomics-vcf-foundation` for a clean stacked review. Do not merge either PR prematurely.

## Run locally

Python 3.11 or 3.12:

```bash
python -m pip install -r src/dashboard/requirements-test.txt
python -m genomics.acquire_public_demo --out-dir data/genomics-public
export ANKH_PUBLIC_DEMO_DIR="$PWD/data/genomics-public"
python -m uvicorn dashboard.app:app --host 127.0.0.1 --port 8000 --no-access-log
```

PowerShell: `$env:ANKH_PUBLIC_DEMO_DIR = (Resolve-Path data/genomics-public).Path` instead of `export`. Open `http://127.0.0.1:8000`. Existing verified demo archive extracts can be used directly as this data directory: the full ClinVar archive is not needed by the app. Startup verifies the pinned catalog hash; no request-time internet annotation or automatic downloads occur.

Without a configured data directory, health/static UI, syntax ingestion and imaging JSON adaptation work. Public demo returns a clear 503; unsupported clinical assertions cannot be accepted without the local catalog. No silently fabricated fallback data.

Select ClinVar or either MAF demo, then **Load demonstration**. ClinVar shows ten genuine variant interpretations: 5 benign, 3 likely pathogenic and 2 pathogenic. MAF examples show 1 and 2 genuine somatic mutation records with unavailable local clinical classifications. Every combined demo uses a labeled synthetic imaging fixture, not a mammogram or model inference. The 5+5 labels describe variants, not benign/malignant patients.

## API contract

| Endpoint | Input | Output |
| --- | --- | --- |
| `GET /health` | none | Local readiness, catalog/demo state, research/unpaired flags |
| `POST /api/parse-variants` | multipart `file`, `provenance` JSON text, `file_format` VCF/MAF, optional `allow_unfiltered` boolean | Existing `ankh.genomics.v1` plus verification status |
| `POST /api/imaging` | multipart `imaging_json`, `provenance` JSON text, optional PNG/JPEG `image` | Validated imaging adapter + metadata-stripped preview data URI |
| `POST /api/report` | JSON with optional `imaging`, `imaging_provenance`, `genomics`; optional `case_id` | Existing `ankh.research.v0.1`, independent streams |
| `POST /api/report/download?format=html` | same report request | Self-contained escaped, printable HTML download |
| `POST /api/report/download?format=json` | same report request | Combined JSON download |
| `GET /api/demo?source=clinvar` | `clinvar`, `maf-1` or `maf-2` | Real genomic report + labeled synthetic imaging and replayable report request |
| `GET /api/demo/imaging` | none | Explicitly synthetic imaging JSON/provenance and fixture preview URL |
| `GET /openapi.json` | none | Machine-readable endpoint definitions; no external Swagger assets |

Imaging input is the original schema 1.0 (`image`, `lesions`, `summary`). Provenance requires `model`, `model_version`, `source_accession`, `data_kind` (`research_output` or `synthetic_fixture`); `checkpoint_sha256` is optional. Identity/version are caller-attributed, not independently checkpoint-verified. `dashboard.integration.adapt_imaging` validates strict fields, finite probabilities, unique lesion IDs, count/max-score/summary consistency and boxes within original dimensions; it calls the existing PR #16 adapter and preserves original output. Rounded probability/threshold values are not used to relabel lesions. No detection returns no invented benign probability. the imaging branch's code and weights are not imported or modified.

Genomic JSON is checked against the existing schema and report builder. Counts/assembly/source context must agree. Clinical assertions must exactly match the reviewed local catalog, including condition/review/origin and separate germline/somatic fields. Forged classifications or source fingerprints reject. A JSON report cannot prove the original uploaded file's bytes: report/export explicitly says `not_reverified_from_json_alone`. The parsing endpoint separately reports `sha256_verified_during_this_request`. No source/sample identity or patient linkage is inferred from hashes.

## Upload and processing limits

- Count actual streamed bytes before parsing, including requests without Content-Length. Maximum request: 21 MB variants; 25 MB imaging+preview; 4 MB report JSON.
- Maximum file: 20 MB; provenance field 100 KB; genomic engine 20 MB decompressed/1 MB line/10,000 parsed records. Dashboard caps retained variants at 1,000. At most two expensive processing calls run concurrently; busy processing returns 429.
- MIME and suffix allowlists, safe filenames; UTF-8 strict JSON, duplicate/nonfinite JSON rejection. VCF sample/GT, multiallelic and structural calls remain explicitly unsupported by the existing engine.
- PNG/JPEG preview up to 40 MP (full-field CBIS-DDSM scans reach about 25-35 MP), matching JSON dimensions; metadata stripped by decoding/re-encoding. No SVG or arbitrary remote image uploads. Demo SVG is application-owned synthetic artwork. Uploaded image and JSON alone do not establish patient identity.
- Temporary genomic files are deleted on success and failure; uploads/previews/reports are not retained server-side. No localStorage/sessionStorage, database, raw upload logging or outbound lookup. Returned reports live in browser memory until cleared or explicitly downloaded.
- No external dashboard assets or permissive CORS. Same-origin POSTs, local allowed hosts, no-store and browser security headers. Run on loopback for the research MVP; authentication and multi-user hosting are out of scope.

## Verification

```bash
python -m unittest discover -s tests/genomics -v
python -m unittest discover -s tests/dashboard -v
python -m playwright install --with-deps chromium
python -m dashboard.browser_smoke --data-dir data/genomics-public
```

Set `ANKH_PUBLIC_DEMO_DIR` for all genuine-data acceptance tests; missing public data is an explicit test skip. Browser smoke runs a temporary loopback server unless `--url` is supplied and shuts it down afterward. It checks real ClinVar/MAF loading, synthetic lesion overlay, actual upload forms/filter toggle, HTML/JSON downloads, malformed input, reset, no browser storage and desktop/mobile width. `CHROMIUM_PATH` optionally selects an installed browser.

Local API integration: 22 passed, including three public-data tests. Existing genomic suite: 49 passed, including five public-data tests. Syntax compilation passes. Local Chromium launch was blocked by the executor's socket restrictions, so live browser verification runs in the GitHub public-data CI job. Final CI/browser evidence and remaining acceptance gaps are tracked in [Issue #19](https://github.com/omarrelhamy/ankh-breast-cancer/issues/19) and the integration PR.

No real model inference, external matched-cohort validation, subtype confirmation or diagnostic performance claim is made. Archived imaging-output acceptance and client approval of the variant-level demonstration remain separate follow-ups; no holdout was accessed or rerun.


## Final integration additions — 28 November 2026

`POST /api/analyze` accepts `mammogram` (PNG/JPEG) and/or `file` (VCF/MAF,
including gzip), genomic `provenance` JSON, `file_format` and
`allow_unfiltered`. Both branches run concurrently with bounded ingress and
processing capacity. Temporary files are removed after both jobs settle.
No patient match is inferred. With no checkpoints configured, mammogram uploads
return 503; genomic-only uploads and existing imaging JSON remain usable.

The UI retains the existing layout and adds a joint-upload form, research
synthesis and optional segmentation polygon JSON. Existing imaging `1.0` is
unchanged. Imported polygons must include `status`, `polygons` (pixel-coordinate
point lists) and `model_version`; unavailable segmentation is explicit. This
branch does not train or manufacture a segmentation model.

`GET /api/schema` serves the authoritative `ankh.multimodal.v1` schema in
`src/dashboard/schemas/multimodal.v1.schema.json`. Existing report `ankh.research.v0.1`
fields remain compatible; its additive `integration` field carries imaging,
`ankh.genomics.integration.v1`, segmentation, deterministic evidence comparison
and limitations. Server validation preserves sample calls and verifies clinical
assertions against the registered local ClinVar catalogs. Imported integration
JSON is revalidated; server processing trust is never inferred from its wrapper.
HTML/JSON export includes the narrative, independent findings and segmentation.

### Genomic upload policy

The legacy `/api/parse-variants` keeps strict parsing by default. Set the form
field `allow_complex=true` to expand up to 16 ALT alleles per record and preserve
supported structural calls. Joint upload and the UI opt in. Original single-sample
haploid/diploid GT and original AD/PL arrays are preserved with explicit ALT
indices; they are not recoded as independent biallelic likelihoods. Counts refer
to expanded allele records. No-call/nonselected ALT calls are excluded.

Symbolic DEL/DUP/INV/INS/CNV and standard breakends remain unresolved, with
original coordinates and no inferred dosage, reference validation, clinical
pathogenicity or subtype. Interval SVs require END (except INS). Multisample,
polyploid, gVCF and spanning-deletion input still requires explicit preprocessing;
unsupported formats fail closed. The 20 MB compressed/decompressed budgets and
2000 retained-variant dashboard cap apply. Offline reference-aware preprocessing
continues through the existing `genomics.prepare_sample_vcf` implementation.

### Local imaging configuration

Mount trusted checkpoints read-only and set `ANKH_IMAGING_CONFIG` to a JSON file:

```json
{"model_version":"operator-verified-checkpoint-release","device":"cpu",
 "detector":{"path":"/models/detector.pt","sha256":"<actual SHA256>"},
 "classifier":{"path":"/models/classifier.pt","sha256":"<actual SHA256>"}}
```

Both hashes are checked before loading the existing `MammogramPipeline` at 1024.
No checkpoint upload or automatic model download is offered. This adapter uses
existing pipeline defaults and checkpoint threshold; it is not a claim of
reproducing the separate frozen M3 evaluation wrapper or the imaging branch's newer research
configuration. Review deployment configuration against the selected release
before calling it a validated model deployment. Actual weights were unavailable
in the implementation environment, so only labelled stub inference was tested.

### Optional constrained LLM reporting

Set `ANKH_LLM_URL` (HTTPS chat-completion-compatible endpoint), `ANKH_LLM_MODEL`
and `ANKH_LLM_API_KEY` on the server. No new SDK is required. The provider receives
only approved sentences and aggregate classification counts. It orders the full
approved sentence set through a strict JSON response; arbitrary clinical prose,
missing/extra clauses and provider failures trigger deterministic fallback.
Identifiers, raw alleles, sources and images are never sent. This is constrained
LLM synthesis, not free-form diagnostic generation. Exports carry the generation
mode. Live provider execution requires operator credentials and was not tested.

### Containers and upload protection

`docker compose up --build` builds the default research target and exposes it only
at `127.0.0.1:8000`. The container runs as UID 10001, read-only, with a bounded
256 MB temporary filesystem, dropped capabilities and no access logging.
`docker build --target vision .` additionally installs existing vision dependencies.
To enable imaging, bind-mount the configuration and checkpoints read-only and
provide `ANKH_IMAGING_CONFIG`; mount verified public examples and set
`ANKH_PUBLIC_DEMO_DIR` to enable local catalog annotation. These mounts are not
included by default. Never bake data, weights or credentials into the image.

For access outside localhost, configure exact `ANKH_ALLOWED_HOSTS` and a strong
`ANKH_ACCESS_TOKEN`; nonlocal host configuration without a token is rejected.
The API accepts Bearer auth; browsers can use HTTP Basic with any username and
the token as password. Use a TLS reverse proxy for remote access. Default compose
is local-only. No hosted deployment or clinical security certification is claimed.
Docker was unavailable locally; the build/runtime smoke test runs in CI.

### Verification

```bash
python -m unittest discover -s tests/genomics -v
python -m unittest discover -s tests/dashboard -v
python -m unittest discover -s tests/genomics_hts -v
```

Real-data checks require `ANKH_PUBLIC_DEMO_DIR`, `ANKH_HTS_DATA` and
`ANKH_FINAL_EXAMPLES` pointing to verified public files and the eight existing
`genomics.final_acceptance` outputs. Raw data stays outside Git. Tests using a
synthetic inference stub are explicitly named and are not real model validation.
