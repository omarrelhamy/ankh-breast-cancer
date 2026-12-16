# Phase scripts

One shell script per phase of the final imaging system. The same scripts run on Kaggle
(where they were run for the reported results) and on any Linux machine.

| Phase | Script | Hardware | Kaggle notebook (owner omarelhamy05) | Output used by |
| --- | --- | --- | --- | --- |
| 1 data + frozen split | `phase1.sh` | CPU | ankh-phase1-data | all |
| 2 mass detector, 1536 px | `phase2.sh` | GPU | ankh-phase2-yolo1536 | 2c, 3, 5 |
| 2b calcification tile detector | `phase2b_calc_tiles.sh` | GPU | ankh-phase2b-tiles | 2c, 3, 5 |
| 2c merge comparison (optional) | `phase2c_merge_eval.sh` | GPU | ankh-phase2c-merge-eval | none (comparison only) |
| 3 three-class B4 classifier | `phase3.sh` | GPU | ankh-phase3-classifier | 4, 5 |
| 4 frozen decision rule | `phase4.sh` | CPU | ankh-phase4-rule | 5 |
| 5 single test run | `phase5.sh` | GPU | ankh-phase5-test | final numbers |
| 6 lesion outlines (optional add-on) | `phase6_segmentation.sh` | GPU | ankh-phase6-segmentation | dashboard outline layer |

`run_all.sh` runs phases 1 to 4 in order in one folder (`RUN_TEST=1` adds Phase 5).
`common.sh` holds the shared paths. Expected GPU time is about 20 hours on a T4.

## Paths

The scripts default to Kaggle's folders and can be pointed anywhere with three
variables:

| Variable | Kaggle default | Meaning |
| --- | --- | --- |
| `WORK` | `/kaggle/working` | where each phase writes its output |
| `INPUT` | `/kaggle/input` | where CBIS-DDSM and earlier phase outputs are searched |
| `SCRATCH` | `/kaggle/temp` | temporary copies, tiles and crops |

Earlier phase outputs are searched in both `INPUT` and `WORK`. Any single input can be
given directly instead: `RAW` (CBIS-DDSM root), `DATA` (Phase 1 `data/` folder), `DET` or
`NEW` (1536 detector `best.pt`), `TILES` (tile detector `best.pt`), `CLS` (classifier),
`RULE` (frozen rule JSON), `EVAL` (Phase 3 evaluation folder).

Local example:

```bash
INPUT=$PWD/local/input WORK=$PWD/local/run SCRATCH=$PWD/local/scratch \
  bash experiments/kaggle/phase1.sh
```

## Data

- **Images:** CBIS-DDSM, from Kaggle
  [`awsaf49/cbis-ddsm-breast-cancer-image-dataset`](https://www.kaggle.com/datasets/awsaf49/cbis-ddsm-breast-cancer-image-dataset)
  (JPEG copy) or the original DICOMs from
  [TCIA](https://www.cancerimagingarchive.net/collection/cbis-ddsm/) (CC BY 3.0).
  Phase 1 downloads the Kaggle copy with `kagglehub` if it is not found under `INPUT`.
- **Patient split:** [`configs/splits/cbis_ddsm_split_manifest.csv`](../../configs/splits/),
  frozen since November 2026 (sha256 `c394cf92…`). Phase 1 stops if the hash differs.
- **Nov 2026 baseline checkpoints** (private Kaggle dataset `ankh-baseline-models`): only
  for the old-vs-new comparisons in Phases 2 and 2c. Without them those comparisons are
  skipped and every other phase runs normally. `BASELINE_DIR` points to a local copy.

## Kaggle notebook cells

On Kaggle a notebook is needed only to get a GPU. Each notebook had one code cell of
this form (internet on, the inputs from the table attached, "GPU T4 x2" for GPU phases;
P100 is not supported by the locked CUDA 13 torch):

```bash
!git clone -q --depth 1 -b <branch> https://github.com/omarrelhamy/ankh-breast-cancer.git
%cd ankh-breast-cancer
!bash experiments/kaggle/<phase script>.sh
```

The branch and commit of each reported run are logged in
[`experiments/runs.csv`](../runs.csv). Phase 2 used `CACHE=none` (disk caching hung on
Kaggle). Training phases stop themselves after `TRAIN_HOURS` (10.5 h on Kaggle) with a
resumable `last.pt`; save the version, then run a new one with that output attached.
