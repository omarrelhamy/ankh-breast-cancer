# Verification suites

Tests stay beside their functioning packages. This directory is the navigation
entrypoint, not a duplicate implementation.

| Suite | Command | What it checks |
| --- | --- | --- |
| Imaging | `uv run --locked python -m pytest -q vision/tests` | Existing data, splits, resume, experiment, KNN, pipeline and segmentation-foundation checks |
| Genomics | `uv run --no-sync python -m unittest discover -s genomics/tests -v` | VCF/MAF, samples, filtering, provenance, catalog annotation and authentic examples |
| HTS | `uv run --no-sync python -m unittest discover -s genomics/hts_tests -v` | Existing sample selection, normalized/reference examples, GIAB and SEQC2 |
| Application | `uv run --no-sync python -m unittest discover -s dashboard/tests -v` | Upload security, schema, simultaneous inputs, reporting, selected release settings and failure paths |
| Browser | `uv run --no-sync python -m dashboard.browser_smoke --data-dir local/demo` | Existing desktop/mobile workflow with public records and synthetic imaging |
| Live release demonstration | `uv run --no-sync python -m scripts.supervisor_demo check --out local/demo` | Mounted selected weights, synthetic image + authentic ClinVar upload, HTML/JSON export |

Install the application extras first using the [meeting instructions](../docs/DEMO_2026-11-29.md).
Public-data tests require `ANKH_PUBLIC_DEMO_DIR`; HTS checks require
`ANKH_HTS_DATA`; archived-envelope checks require `ANKH_FINAL_EXAMPLES`.
`ANKH_PAIRED_SOURCE_DIR` enables the existing public metadata audit. Set these to
verified source directories, not fabricated fixtures. Without them tests explicitly
skip; a skipped source check is not a completed validation.

No test commands above initiate training or repeat the final holdout. The live
release check is a software demonstration on a clearly labelled synthetic image;
it is not an accuracy evaluation. Current measured outcomes are recorded in
[results](../results/consolidation_verification_2026-11-28.json).

For the supervisor's real-mammogram check, add `--research-image local/meeting-inputs/real-mammogram/mammogram.jpg` to the live demonstration command. It uses separate report filenames and preserves the synthetic-test receipt.
