# ANKH dashboard

FastAPI backend with a plain HTML/CSS/JavaScript page. It runs the final imaging system
(release `imaging-v1.0`) on a mammogram, reads a VCF/MAF file against ClinVar, and exports
one report with the two results kept separate.

## Run

On Windows, from the repository folder:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1
```

Other systems: see *Start the dashboard* in the [root README](../../README.md). The models load
in the background (about a minute); the top bar shows when they are ready. If the ClinVar
download fails, the dashboard starts with imaging only; run the script again later.

## Use

1. **Mammogram:** pick a sample or upload a PNG/JPEG (up to 20 MB and 40 megapixels; 16-bit
   PNGs are scaled to 8-bit).
2. **Genetic test file (optional):** pick a sample VCF or upload a `.vcf` / `.vcf.gz` file. The
   header must contain `##reference=GRCh38` (or GRCh37). Only `PASS` records are kept unless you
   turn on the option for files without FILTER.
3. Press **Analyze case**.

The page is in English with an Arabic switch (`?lang=ar`). Reports download as PDF, HTML or JSON.
The image and the VCF are unpaired by design, so there is no combined score.

The sample mammograms open with the saved output of the frozen system
(`docs/demo/results/*.json`) and show the known diagnosis. Uploads always run the models.

## API

| Endpoint | Input | Output |
| --- | --- | --- |
| `GET /health` | none | Readiness of the catalog and the models |
| `POST /api/analyze` | `mammogram` (PNG/JPEG) and/or `file` (VCF/MAF), optional `provenance`, `file_format`, `allow_unfiltered` | Both results, the report and a preview |
| `POST /api/parse-variants` | `file`, `provenance`, `file_format`, optional `allow_unfiltered`, `allow_complex` | `ankh.genomics.v1` |
| `POST /api/imaging` | `imaging_json`, `provenance`, optional `image` | Checked imaging result and preview |
| `POST /api/report` | JSON with `imaging`, `imaging_provenance`, `genomics`, `case_id` (all optional) | `ankh.research.v0.1` report |
| `POST /api/report/download?format=pdf\|html\|json` | Same as `/api/report` | Report file |
| `GET /api/samples`, `GET /api/samples/{kind}/{name}` | none | Sample files and saved results |
| `GET /api/schema` | none | `ankh.multimodal.v1` schema |
| `GET /openapi.json` | none | Endpoint definitions |

Without configured models a mammogram upload returns 503; genomics still works.

## Validation and limits

- Request bytes are counted while they stream. Files are limited to 20 MB, report JSON to 4 MB,
  provenance to 100 KB. At most two heavy jobs run at once; more return 429.
- Genomic input is limited to 20 MB decompressed, 10,000 records and 2,000 retained variants.
- Images are decoded and re-encoded, which removes metadata. Uploads are processed in memory or
  temporary files and deleted afterwards. Nothing is kept in the browser or on the server.
- Lesion probabilities, counts and boxes must be consistent. Clinical classifications must match
  the pinned local ClinVar catalog exactly, so forged ones are rejected.
- `allow_complex` (used by `/api/analyze`) expands up to 16 ALT alleles per record and keeps the
  original GT, AD and PL values. Symbolic DEL/DUP/INV/INS/CNV and breakends stay unresolved.
  Multisample, polyploid and gVCF input is rejected; see `genomics.prepare_sample_vcf`.

## Configuration

| Variable | Purpose |
| --- | --- |
| `ANKH_IMAGING_CONFIG` | JSON release file with the path and SHA-256 of each checkpoint, such as a copy of [configs/imaging-release.json](../../configs/imaging-release.json). Hashes are checked before loading |
| `ANKH_PUBLIC_DEMO_DIR` | Folder with the ClinVar demo catalog |
| `ANKH_SAMPLES_DIR` | Folder with the sample files |
| `ANKH_WARMUP=1` | Load the models at startup |
| `ANKH_ALLOWED_HOSTS`, `ANKH_ACCESS_TOKEN` | Needed for access from other machines. Use a TLS reverse proxy; the token works as Bearer or as the Basic password |
| `ANKH_LLM_URL`, `ANKH_LLM_MODEL`, `ANKH_LLM_API_KEY` | Optional. The provider only orders approved sentences; any other answer falls back to the built-in text. Not tested against a live provider |

`docker compose up --build` serves the API at `127.0.0.1:8000` as a read-only container without
models. `docker build --target vision .` adds the imaging packages. Mount the weights and the
configuration read-only; never put data, weights or credentials in the image.

## Public demo on Vercel

`scripts/build_vercel_bundle.py` generates the deploy folder from `deploy/vercel/`: the code, the
sample images with their saved results and the ClinVar subset. It holds no weights. The app
downloads them into `/tmp` on the first live analysis and checks the hashes.

One-time setup:

1. In Vercel, open Account Settings > Tokens and create a token.
2. In the GitHub repository, open Settings > Secrets and variables > Actions and add it as
   `VERCEL_TOKEN`.
3. Run the workflow **Deploy public demo to Vercel**. The run summary prints the public URL.

On the free plan uploads are limited to 4.4 MB. The first live analysis after a quiet period
takes about 30 to 60 seconds.

## Tests

```bash
python -m unittest discover -s tests/dashboard -v
python -m playwright install chromium
python -m dashboard.browser_smoke --data-dir local/genomics-public
```

Set `ANKH_PUBLIC_DEMO_DIR` to include the public-data tests. `CHROMIUM_PATH` selects an installed
browser.
