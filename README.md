# ANKH

**Breast cancer detection from mammograms, with a simulated genomic evidence panel.**
UPEI Cairo graduation project · Omar Elhamy and Mohamed Rabie
Supervisor: Dr. Hisham Hussein · Client: Eng. Paula Kamel, Ankh Bio

[![Checks](https://github.com/omarrelhamy/ankh-breast-cancer/actions/workflows/checks.yml/badge.svg)](https://github.com/omarrelhamy/ankh-breast-cancer/actions/workflows/checks.yml)
· **Live demo:** https://ankh-demo.vercel.app
· **Weights:** release [`imaging-v1.0`](https://github.com/omarrelhamy/ankh-breast-cancer/releases/tag/imaging-v1.0)

> Research prototype. Not clinically validated. Do not use for diagnosis.

![ANKH dashboard: a mammogram reported as Likely cancer, with the spots the AI checked](docs/demo/screenshots/02-likely-cancer.png)

## What it does

1. **Two detectors (YOLOv8s)** find suspicious regions and draw boxes: one at
   1536 px for masses, one on full-resolution 1024 px tiles for calcifications.
   Their boxes are merged (NMS) and the top 10 are kept.
2. **Classifier (EfficientNet-B4)** scores each box as benign, malignant or normal tissue.
3. **Decision rule** (frozen on validation): a mammogram is flagged when any box's
   malignant probability reaches 0.1976.
4. **Genomics panel** reads a VCF/MAF file and flags known breast-cancer variants
   using ClinVar. It is a **simulation**: no public dataset pairs a patient's
   mammogram with that patient's genome, so image and genome are never matched.
5. **Lesion outlines (optional add-on, U-Net)** draw the lesion's outline inside each
   mass box. They never change a box, a score or the decision.
6. **Dashboard** (FastAPI) accepts both uploads and exports a PDF/HTML/JSON report.

## Current results

Final imaging system (release [`imaging-v1.0`](https://github.com/omarrelhamy/ankh-breast-cancer/releases/tag/imaging-v1.0)),
frozen on validation and run **once** on the test set (10 Dec 2026). 95% bootstrap
intervals in brackets.

| Whole system, per mammogram | Mammograms | F1 | Recall | Precision | Specificity | ROC AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Final system, test** | 676 (282 malignant) | **0.629** [0.585–0.669] | 0.734 | 0.551 | 0.571 | **0.730** [0.690–0.769] |
| Final system, validation (tuned here) | 348 | 0.729 [0.677–0.779] | 0.806 | 0.665 | – | 0.801 [0.753–0.849] |
| Original baseline, test (14 Nov) | 709 | 0.628 | 0.831 | 0.505 | – | 0.697 |

- On test the final system finds 204 of 405 masses and 90 of 382 calcifications
  (the 1536 detector alone finds 54 calcifications). With the same classifier and
  rule, the 1536 detector alone scores F1 0.601 and the tile detector alone 0.611,
  so merging the two helps.
- The validation numbers are optimistic: the rule and threshold were picked on those
  348 mammograms. Quote the test number. The test set must not be
  used for any further tuning.
- **Goal:** whole-mammogram F1 ≥ 0.70 with recall ≥ 0.80. Reached on validation, **not
  on test** (0.629). Versus the original baseline, test AUC rose from 0.697 to 0.730
  and precision from 0.505 to 0.551, while F1 stayed level and recall fell.

Lesion outlines (U-Net, 16 Dec 2026), mean Dice per lesion on the **test** lesions,
scored once after picking the epoch on validation. "Shifted box" moves and resizes the
box by up to 15% to imitate a detector box. An ellipse that fills the box is the baseline.

| Test lesions | U-Net, true box | Ellipse, true box | U-Net, shifted box | Ellipse, shifted box |
| --- | ---: | ---: | ---: | ---: |
| Masses (405) | **0.899** | 0.864 | **0.845** | 0.788 |
| Calcifications (382) | 0.856 | **0.873** | **0.802** | 0.794 |

Lesion boxes are tight, so even an ellipse scores high. The U-Net adds a real but
modest gain on masses and none on calcifications (CBIS-DDSM outlines calcification
clusters loosely), so the dashboard draws outlines for masses only. Full numbers:
[experiments/results/phase6_segmentation_2026_12_16.json](experiments/results/phase6_segmentation_2026_12_16.json).

Every experiment, kept or rejected, is one row in [experiments/runs.csv](experiments/runs.csv).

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

Data, crops, model weights and credentials are never committed. The final weights are
attached to the GitHub release `imaging-v1.0`; older checkpoints are on Kaggle or
Google Drive, as logged in `runs.csv`.

## How to run

**Windows, one command** (from the repository root in PowerShell): installs everything,
downloads the weights and opens the dashboard. Run it again any time; finished steps are skipped.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1
```

**Public web demo:** see *Public demo on Vercel* in `src/dashboard/README.md`
(one GitHub secret, then one workflow run).

**Step by step (any OS):**

Needs Python 3.11 and [uv](https://docs.astral.sh/uv/) 0.13.x. Run everything from
the repository root.

```bash
uv python install 3.11
uv sync --locked
uv pip install --python .venv -r src/dashboard/requirements-test.txt
uv pip install --python .venv pysam==0.23.3   # Linux/macOS only, for tests/genomics_hts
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

**Add the trained models:** download the three checkpoints of the final system from
the [`imaging-v1.0` release](https://github.com/omarrelhamy/ankh-breast-cancer/releases/tag/imaging-v1.0)
into `local/models/`:

```bash
uv run --no-sync python -m vision.download_weights   # about 115 MB, hashes checked
uv run --no-sync python -m dashboard.supervisor_demo prepare --genomics-dir local/genomics-public --models-dir local/models --out local/demo-models
uv run --no-sync python -m dashboard.supervisor_demo serve --out local/demo-models --port 8000
```

`vision.download_weights` uses only the Python standard library (no `gh` CLI needed,
works on Windows) and checks each SHA-256 against
[configs/imaging-release.json](configs/imaging-release.json); the dashboard checks them
again before anything loads. No GPU is needed: on a 4-core CPU one full-field
mammogram takes about 8 to 22 seconds (the first upload also loads the models and can
take about a minute).
Sample mammograms to upload are in [docs/demo/](docs/demo/). To run the final system without the dashboard:
`python -m vision.system --image scan.jpg --mass-detector local/models/yolov8s_mass_1536.pt
--calc-detector local/models/yolov8s_calc_tiles_1024.pt --classifier local/models/b4_3class.pt
--threshold 0.1976 --out results/`. The original two-model baseline is still described in
[configs/imaging-release.example.json](configs/imaging-release.example.json).

**Check that your copy reproduces the published outputs** (after `vision.download_weights`):

```bash
uv run --no-sync python scripts/verify_demo_results.py   # 4/4 samples must match
```

It runs the frozen system on the four sample mammograms in `docs/demo/` and compares every
box and probability with the saved results. A fresh clone matched all four exactly
(19 Dec 2026). The test-set numbers themselves come from the Phase 5 run on Kaggle; to
redo them, see *Training* below.

**Container:** `docker compose up --build` serves the API on port 8000.

### Local setup in VS Code (Windows)

1. Run `scripts\run_demo.ps1` once (see above). It creates `.venv` from the pinned
   `uv.lock`, puts the weights in `local\models\` and opens the dashboard. Stop it with Ctrl+C.
2. Install the test packages:
   `uv pip install --python .venv -r src/dashboard/requirements-test.txt`
3. In VS Code choose *File > Open Folder* and pick the repository folder. The committed
   `.vscode/` settings select `.venv` and set `PYTHONPATH=src`. Install the Microsoft
   Python extension if VS Code asks.
4. Press **F5** (*Dashboard*) to start the dashboard at <http://127.0.0.1:8000> with the
   debugger attached. Run the tests from the *Testing* panel, or use the commands below.

| Weight file in `local/models/` | Role | Needed for |
| --- | --- | --- |
| `yolov8s_mass_1536.pt` | Mass detector | Mammogram analysis |
| `yolov8s_calc_tiles_1024.pt` | Calcification detector | Mammogram analysis |
| `b4_3class.pt` | Classifier | Mammogram analysis |
| `unet_best.pt` | Lesion outlines | Outlines |

`python -m vision.download_weights` fetches the files and checks their hashes. The tests
and the genomics panel need no weights. Training needs CBIS-DDSM and a GPU (see *Training*).

**Tests:**

```bash
uv run --no-sync python -m pytest -q tests/vision
uv run --no-sync python -m unittest discover -s tests/genomics -v
uv run --no-sync python -m unittest discover -s tests/dashboard -v
```

Some genomics and dashboard tests skip unless public data is downloaded
(`ANKH_PUBLIC_DEMO_DIR=local/genomics-public`). CI runs all suites on every push.

## Training (GPU)

Everything is plain Python modules in `src/` driven by one shell script per phase in
[experiments/kaggle/](experiments/kaggle/); there are no notebooks in the pipeline. On
Kaggle, a notebook cell only clones this repository and runs the script (Kaggle needs a
notebook to get a GPU). On any Linux machine with a GPU, run the same scripts from the
repository root; `WORK`, `INPUT` and `SCRATCH` replace Kaggle's folders (see
[experiments/kaggle/README.md](experiments/kaggle/README.md)). One command reproduces
phases 1 to 4 in one folder (`RUN_TEST=1` adds Phase 5):

```bash
bash experiments/kaggle/run_all.sh   # CBIS-DDSM in local/input/ or downloaded; ~20 GPU h on a T4
```

**Data:** CBIS-DDSM from Kaggle
[`awsaf49/cbis-ddsm-breast-cancer-image-dataset`](https://www.kaggle.com/datasets/awsaf49/cbis-ddsm-breast-cancer-image-dataset)
or [TCIA](https://www.cancerimagingarchive.net/collection/cbis-ddsm/) (CC BY 3.0). The
frozen patient split is committed in [configs/splits/](configs/splits/) (sha256
`c394cf92…`); Phase 1 stops if it differs. The private Nov 2026 baseline checkpoints are
optional and only used for old-vs-new comparisons.


| Phase | Script | What it does | GPU |
| --- | --- | --- | --- |
| 1 | `bash experiments/kaggle/phase1.sh` | Full-resolution two-class data on the fixed patient split | no |
| 2 | `IMGSZ=1536 BATCH=4 bash experiments/kaggle/phase2.sh` | YOLOv8s at 1536 px (masses) | yes |
| 2b | `bash experiments/kaggle/phase2b_calc_tiles.sh` | YOLOv8s on 1024 px tiles (calcifications) | yes |
| 2c | `bash experiments/kaggle/phase2c_merge_eval.sh` | Validation of both detectors and their merge | yes |
| 3 | `DET_IMGSZ=1536 bash experiments/kaggle/phase3.sh` | Three-class EfficientNet-B4 on merged-system crops | yes |
| 4 | `bash experiments/kaggle/phase4.sh` | Pick and freeze the decision rule on validation | no |
| 5 | `bash experiments/kaggle/phase5.sh` | The single test-set run of the frozen system | yes |

Each script's header lists the inputs it expects. Scripts write resumable checkpoints
and stop before the session limit. Rules: keep the existing patient split, tune on
validation only, change one thing per run, and open the test set once at the end.

## Known limits

- Trained and evaluated on **CBIS-DDSM only**: one public dataset of scanned film.
- CBIS-DDSM has **no healthy mammograms**; every image contains a lesion.
- Validation (348) is small, so the validation-tuned threshold did not carry fully to test (F1 0.729 → 0.629).
- **Not clinically validated.** Scores are research metrics on public data.
- The **VCF part is simulated**: images and genomes come from different people,
  pairing is always unverified, subtype is never confirmed, and no combined
  malignancy probability is reported.
- Lesion outlines are measured on crops around lesion boxes, not end to end on the
  detector's own boxes, and are drawn for masses only.

## More

- [Academic deliverables, papers and requirements](docs/academic/README.md)
- [Research](docs/research/README.md) · [Methodology](docs/methodology/README.md) · [Evidence files](docs/evidence/)
- Older handoff and status documents were removed during cleanup; they remain in
  Git history at commit `5ef832b`.

## Data and credits

- Mammograms: CBIS-DDSM. Sawyer-Lee R, Gimenez F, Hoogi A, Rubin D. *Curated Breast
  Imaging Subset of Digital Database for Screening Mammography (CBIS-DDSM)* [Data set].
  The Cancer Imaging Archive, 2016. https://doi.org/10.7937/K9/TCIA.2016.7O02S9CY (CC BY 3.0).
  The sample images in `docs/demo/` are copies of CBIS-DDSM test images.
- Variant classes: ClinVar (NCBI). Sample VCFs are simulated profiles built from public
  ClinVar records.
- Built by Omar Elhamy and Mohamed Rabie (UPEI Cairo), supervised by Dr. Hisham Hussein,
  for Ankh Bio.

## License

Code: [MIT](LICENSE). The license covers the code in this repository only. CBIS-DDSM images
(including the samples in `docs/demo/`) stay under CC BY 3.0, ClinVar data under NCBI's
terms, and the bundled fonts under the SIL Open Font License.
