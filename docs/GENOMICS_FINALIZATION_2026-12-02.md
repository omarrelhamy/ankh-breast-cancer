# Genomics handoff for Dr. Hisham Hussein

**2 December 2026 · ANKH · PR #26**

## Software verification

| Workflow | Result |
| --- | --- |
| Reproducible setup | Both existing uv locks passed `uv lock --check`. A fresh Python 3.11.17 environment installed the pinned dashboard dependencies and pysam 0.23.3. The lightweight local server started and served the dashboard. |
| VCF/MAF and HTS processing | Local suites passed 56 genomic and 9 HTS checks. Nine genomic and seven HTS source-dependent checks skipped locally. |
| Joint upload and export | Local dashboard suite passed 34 checks, including multipart image + VCF upload with a labelled imaging stub, temporary-file cleanup, HTML/JSON exports and release configuration. Seven source-dependent checks skipped locally. A separate loopback Uvicorn smoke passed dashboard load, VCF multipart parsing and both exports. |
| Authentic ClinVar and TCGA examples | The successful source and HTS workflows at `bdbaf314` covered the pinned ClinVar catalog and the two open TCGA-BRCA masked MAFs. ClinVar yields 5 benign, 3 likely pathogenic and 2 pathogenic **variant classifications**. A separate catalog exercises uncertain and conflicting evidence. The MAF examples retain 1 and 2 somatic rows respectively. |
| Selected imaging checkpoints | The archived 28 November receipt records successful joint upload of a CBIS-DDSM development mammogram and the ClinVar catalog using the selected YOLOv8s/B4 weights, with both exports. The development image and checkpoint files were unavailable for local replay in this pass. |

Cloud access to both official genomic download hosts returned HTTP 403, so the
authentic examples were verified through the existing CI at the inspected PR
head. Compilation passed locally. The full imaging installation, trained
inference and browser workflow were covered by earlier evidence or CI as linked
below. No holdout run was performed.

[Source and browser checks](https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/46164140682) ·
[HTS and authentic integration checks](https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/46164140679) ·
[Real-mammogram demonstration receipt](../results/real_mammogram_demonstration_2026-11-28.json)

## Local startup and demonstration inputs

Clone and enter the PR branch once using your existing GitHub access.

```bash
git clone --branch integration/supervisor-demo-2026-11-29 https://github.com/omarrelhamy/ankh-breast-cancer.git
cd ankh-breast-cancer
```

For the lightweight genomics demonstration in Bash, use Python 3.11 and uv
0.13.5 or later in the 0.13 series. This installs the API and parser dependencies
without the imaging stack. Run from the repository root.

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv -r dashboard/requirements.txt pysam==0.23.3
source .venv/bin/activate
python -m genomics.acquire_public_demo --out-dir local/genomics-public
python -m scripts.supervisor_demo prepare --genomics-dir local/genomics-public --out local/genomics-demo
python -m scripts.supervisor_demo serve --out local/genomics-demo --port 8765
```

If you have the existing meeting ZIP, extract it to `local/meeting-inputs` as
described in the [meeting runbook](DEMO_2026-11-29.md). Use
`--genomics-dir local/meeting-inputs/genomics/examples` in the prepare command
to reuse the verified inputs. Choose a fresh output directory for each prepare
run. The acquisition command requires network access to NCBI and GDC.

Open `http://127.0.0.1:8765`. In a second Bash terminal at the repository root, run:

```bash
source .venv/bin/activate
python -m scripts.supervisor_demo check --out local/genomics-demo --url http://127.0.0.1:8765
```

- Upload `local/genomics-demo/clinvar_demo.vcf` with
  `local/genomics-demo/genomic-provenance.json`. Choose VCF and explicitly
  allow unfiltered catalog records. The command above checks the upload and
  writes the HTML and JSON exports into `local/genomics-demo`.
- Load the two existing TCGA-BRCA MAF examples in the dashboard selector
  (`maf-1` and `maf-2`). Their filenames, GDC accessions and hashes are in
  the [source manifest](../genomics/sources/public_demo_manifest.json).
  Export either report and confirm the `unpaired_demo` status.
- For joint image + VCF upload, use the [full meeting runbook](DEMO_2026-11-29.md)
  on Linux or Windows with the selected checkpoint files and authorized
  development image. The lightweight setup demonstrates genomic upload and
  exports. Image inference requires configured checkpoints.

## Future imaging releases and clinical work

Use the existing `ANKH_IMAGING_CONFIG` and
[release template](../configs/imaging-release.example.json) for a compatible
YOLOv8s/B4 release. In an operator-local copy, set the model version, checkpoint
paths and SHA256 hashes, and the approved release settings. Relative paths are
resolved from the config file. Restart the service after replacing the config,
then rerun joint upload and both exports. Keep imaging output `1.0`, the
`ankh.multimodal.v1` envelope, and nested `ankh.genomics.integration.v1`.
The release tests verify hash enforcement and adapter behavior with fixtures.
A different architecture or output shape needs its own adapter and acceptance
checks. Future checkpoint binaries still require a smoke test when available.

The 5 benign + 5 malignant **diagnosed-patient VCF** requirement is outstanding.
Clinical evaluation needs an authorized, clinically characterized cohort with
verified linkage between mammography, genomic specimen and diagnostic reference
labels, along with independent validation. The existing image, ClinVar and TCGA
examples are independently sourced. Reports retain `unpaired_demo`, subtype
`not_evaluable` and a null combined malignancy probability. No genomic diagnostic
accuracy has been established.
