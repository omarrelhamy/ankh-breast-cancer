# ANKH independent-evidence dashboard

FastAPI backend + plain HTML/CSS/JavaScript. No React, database, model runtime, LLM service or deployment infrastructure. Based on draft PR #16 at `a7d673bd5b99c5fbebc2fcdeee3eced4509194ec`; the completed genomic modules and imaging models are unchanged. Integration PR targets `feat/genomics-vcf-foundation` for a clean stacked review. Do not merge either PR prematurely.

## Run locally

Python 3.11 or 3.12:

```bash
python -m pip install -r dashboard/requirements-test.txt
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

Imaging input is the original schema 1.0 (`image`, `lesions`, `summary`). Provenance requires `model`, `model_version`, `source_accession`, `data_kind` (`research_output` or `synthetic_fixture`); `checkpoint_sha256` is optional. Identity/version are caller-attributed, not independently checkpoint-verified. `dashboard.integration.adapt_imaging` validates strict fields, finite probabilities, unique lesion IDs, count/max-score/summary consistency and boxes within original dimensions; it calls the existing PR #16 adapter and preserves original output. Rounded probability/threshold values are not used to relabel lesions. No detection returns no invented benign probability. Agent 1's code and weights are not imported or modified.

Genomic JSON is checked against the existing schema and report builder. Counts/assembly/source context must agree. Clinical assertions must exactly match the reviewed local catalog, including condition/review/origin and separate germline/somatic fields. Forged classifications or source fingerprints reject. A JSON report cannot prove the original uploaded file's bytes: report/export explicitly says `not_reverified_from_json_alone`. The parsing endpoint separately reports `sha256_verified_during_this_request`. No source/sample identity or patient linkage is inferred from hashes.

## Upload and processing limits

- Count actual streamed bytes before parsing, including requests without Content-Length. Maximum request: 21 MB variants; 25 MB imaging+preview; 4 MB report JSON.
- Maximum file: 20 MB; provenance field 100 KB; genomic engine 20 MB decompressed/1 MB line/10,000 parsed records. Dashboard caps retained variants at 1,000. At most two expensive processing calls run concurrently; busy processing returns 429.
- MIME and suffix allowlists, safe filenames; UTF-8 strict JSON, duplicate/nonfinite JSON rejection. VCF sample/GT, multiallelic and structural calls remain explicitly unsupported by the existing engine.
- PNG/JPEG preview up to 16 MP, matching JSON dimensions; metadata stripped by decoding/re-encoding. No SVG or arbitrary remote image uploads. Demo SVG is application-owned synthetic artwork. Uploaded image and JSON alone do not establish patient identity.
- Temporary genomic files are deleted on success and failure; uploads/previews/reports are not retained server-side. No localStorage/sessionStorage, database, raw upload logging or outbound lookup. Returned reports live in browser memory until cleared or explicitly downloaded.
- No external dashboard assets or permissive CORS. Same-origin POSTs, local allowed hosts, no-store and browser security headers. Run on loopback for the research MVP; authentication and multi-user hosting are out of scope.

## Verification

```bash
python -m unittest discover -s genomics/tests -v
python -m unittest discover -s dashboard/tests -v
python -m playwright install --with-deps chromium
python -m dashboard.browser_smoke --data-dir data/genomics-public
```

Set `ANKH_PUBLIC_DEMO_DIR` for all genuine-data acceptance tests; missing public data is an explicit test skip. Browser smoke runs a temporary loopback server unless `--url` is supplied and shuts it down afterward. It checks real ClinVar/MAF loading, synthetic lesion overlay, actual upload forms/filter toggle, HTML/JSON downloads, malformed input, reset, no browser storage and desktop/mobile width. `CHROMIUM_PATH` optionally selects an installed browser.

Local API integration: 22 passed, including three public-data tests. Existing genomic suite: 49 passed, including five public-data tests. Syntax compilation passes. Local Chromium launch was blocked by the executor's socket restrictions, so live browser verification runs in the GitHub public-data CI job. Final CI/browser evidence and remaining acceptance gaps are tracked in [Issue #19](https://github.com/omarrelhamy/ankh-breast-cancer/issues/19) and the integration PR.

No real model inference, external matched-cohort validation, subtype confirmation or diagnostic performance claim is made. Archived imaging-output acceptance and client approval of the variant-level demonstration remain separate follow-ups; no holdout was accessed or rerun.
