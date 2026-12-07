# ANKH

**Breast cancer detection from mammograms, with a simulated genomic evidence panel.**
UPEI Cairo graduation project · Omar Elhamy and Mohamed Rabie
Supervisor: Dr. Hisham Hussein · Client: Eng. Paula Kamel, Ankh Bio

> Research prototype. Not clinically validated. Do not use for diagnosis.

## What it does

1. **Detector (YOLOv8s)** finds suspicious regions on a mammogram and draws boxes.
2. **Classifier (EfficientNet-B4)** scores each box as benign or malignant.
3. **Decision rule** turns the box scores into one answer per mammogram.
4. **Genomics panel** reads a VCF/MAF file and flags known breast-cancer variants
   using ClinVar. It is a **simulation**: no public dataset pairs a patient's
   mammogram with that patient's genome, so image and genome are never matched.
5. **Dashboard** (FastAPI) accepts both uploads and exports an HTML/JSON report.

Imaging is the only active workstream. The genomics module is frozen until the
imaging work is finished.

## Current results

Baseline: the frozen original pipeline, run **once** on the test set (14 Nov 2026).

| Level | Test set | F1 | Recall | Precision | ROC AUC |
| --- | --- | ---: | ---: | ---: | ---: |
| Detector, per lesion | 787 lesions | 0.212 | 0.488 | 0.135 | – |
| Classifier, per GT crop | 787 crops | 0.681 | – | – | 0.806 |
| **Whole system, per mammogram** | 709 mammograms | **0.628** | 0.831 | 0.505 | 0.697 |

On the 348 validation mammograms the whole system scores F1 0.646, recall 0.844.
The detector finds 42 of 197 calcifications (21%) and 123 of 208 masses (59%).

**Goal:** whole-mammogram F1 ≥ 0.70 with recall ≥ 0.80. Every experiment, kept or
rejected, is one row in [experiments/runs.csv](experiments/runs.csv).

## Repository layout

| Path | Contents |
| --- | --- |
| `src/vision/` | Data preparation, detector and classifier training, inference pipeline |
| `src/genomics/` | VCF/MAF parsing, ClinVar annotation, public-source manifests |
| `src/dashboard/` | FastAPI app, dashboard page, schemas, reports, demo CLI |
| `tests/` | `vision/`, `genomics/`, `genomics_hts/`, `dashboard/` test suites |
| `experiments/` | `runs.csv`, one-off scripts and notebooks, past experiment records |
| `configs/` | Inference settings and the selected model release (paths + hashes) |
| `docs/` | Academic deliverables, research, methodology and evidence files |

Data, crops, model weights and credentials are never committed. Checkpoints live on
Google Drive and their location is logged in `runs.csv`.

## How to run

Needs Python 3.11 and [uv](https://docs.astral.sh/uv/) 0.13.x. Run everything from
the repository root.

```bash
uv python install 3.11
uv sync --locked
uv pip install --python .venv -r src/dashboard/requirements-test.txt pysam==0.23.3
export PYTHONPATH=src          # Windows PowerShell: $env:PYTHONPATH='src'
```

**Start the dashboard** (downloads public ClinVar/TCGA examples, needs internet once):

```bash
uv run --no-sync python -m genomics.acquire_public_demo --out-dir local/genomics-public
uv run --no-sync python -m dashboard.supervisor_demo prepare --genomics-dir local/genomics-public --out local/demo
uv run --no-sync python -m dashboard.supervisor_demo serve --out local/demo --port 8000
```

Open <http://127.0.0.1:8000>. Without model weights the genomics panel works and image
upload returns a clear "model not configured" error.

**Add the trained models:** download the two selected checkpoints from Drive,
save them as `local/models/yolo.pt` and `local/models/b4.pt`, then prepare again
with `--models-dir local/models --out local/demo-models` and serve that folder.
Their SHA-256 hashes are checked against
[configs/imaging-release.example.json](configs/imaging-release.example.json).
Checkpoints: [YOLOv8s](https://drive.google.com/file/d/1er7jkR90NgNCNb4Iwg5E6JnPQRiJJZVs/view) ·
[EfficientNet-B4](https://drive.google.com/file/d/1qBZO6rjuqfDOYh_r6zF47qlXQ1P6NP4S/view).

**Container:** `docker compose up --build` serves the API on port 8000.

**Tests:**

```bash
uv run --no-sync python -m pytest -q tests/vision
uv run --no-sync python -m unittest discover -s tests/genomics -v
uv run --no-sync python -m unittest discover -s tests/dashboard -v
```

Some genomics and dashboard tests skip unless public data is downloaded
(`ANKH_PUBLIC_DEMO_DIR=local/genomics-public`). CI runs all suites on every push.

## Training (GPU)

Training runs on a free cloud GPU (Kaggle or Colab), never in this repository.
Each run saves a checkpoint to Drive every epoch so a disconnected session can
resume. Rules: keep the existing patient split, tune on validation only, change one
thing per run, and open the test set once at the end.

## Known limits

- Trained and evaluated on **CBIS-DDSM only**: one public dataset of scanned film.
- CBIS-DDSM has **no healthy mammograms**; every image contains a lesion.
- **Not clinically validated.** Scores are research metrics on public data.
- The **VCF part is simulated**: images and genomes come from different people,
  pairing is always unverified, subtype is never confirmed, and no combined
  malignancy probability is reported.
- Segmentation is not trained; the dashboard shows boxes only.

## More

- [Academic deliverables, papers and requirements](docs/academic/README.md)
- [Research](docs/research/README.md) · [Methodology](docs/methodology/README.md) · [Evidence files](docs/evidence/)
- Older handoff and status documents were removed during cleanup; they remain in
  Git history at commit `5ef832b`.
