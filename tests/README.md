# Tests

Run from the repository root with `PYTHONPATH=src`.

| Suite | Command | Checks |
| --- | --- | --- |
| Imaging | `python -m pytest -q tests/vision` | Data preparation, patient splits, resume, pipeline, experiments |
| Genomics | `python -m unittest discover -s tests/genomics -v` | VCF/MAF parsing, filtering, ClinVar annotation, reports |
| HTS | `python -m unittest discover -s tests/genomics_hts -v` | pysam/bcftools preprocessing, GIAB and SEQC2 checks |
| Dashboard | `python -m unittest discover -s tests/dashboard -v` | Uploads, schema, joint image + VCF flow, exports, release config |
| Browser | `python -m dashboard.browser_smoke --data-dir local/genomics-public` | Desktop and mobile page workflow |

Tests that need public data skip unless these are set: `ANKH_PUBLIC_DEMO_DIR`
(genomics/dashboard), `ANKH_HTS_DATA` (HTS), `ANKH_FINAL_EXAMPLES` (archived envelopes).
A skipped check is not a passed check. No test trains a model or touches the test set.
