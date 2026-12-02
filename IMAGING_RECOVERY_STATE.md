# Imaging recovery | December 2, 2026

PR #21 and Issue #15. Recovered the December 2 experiment from PR head
`b3011584c2c95b8690e5ed7239c6b8b5b9dfbe27` and its
[Drive checkpoints and shards](https://drive.google.com/drive/folders/1mTOxKOJ7FD0D6Qf7WxxjY1O0-0wex74_).
Existing source, weights and splits were preserved. The hidden holdout stayed closed.

## A and B | Development results

All mammogram rows use the same 348 development mammograms from 183 patients.
The frozen B4 heads were originally fitted on 483 proposals from the training-only
192-mammogram archive. The 287 background surrogates have clearance from all
recorded boxes after padding. They are annotation-relative and lack independent
confirmation of normal tissue. Ambiguous proposals were excluded from head
fitting. The original B4 weights and 10% context padding were retained.
Each candidate cutoff was calibrated outside its evaluation patient fold.
These comparisons are exploratory development estimates.

| Mammogram variant | F1 | Δ F1 | Precision | Recall | Specificity | Accuracy | AUC | TN / FP / FN / TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Original YOLO + B4 | .645933 | — | .5233 | .8438 | .3457 | .5747 | .7115 | 65 / 123 / 25 / 135 |
| Presence-weighted maximum | .635071 | −.010862 | .5115 | .8375 | .3191 | .5575 | .7050 | 60 / 128 / 26 / 134 |
| Three-class head maximum | .629630 | −.016303 | .5000 | .8500 | .2766 | .5402 | .6926 | 52 / 136 / 24 / 136 |
| Presence with bounded aggregation | .627635 | −.018298 | .5019 | .8375 | .2926 | .5431 | .7034 | 55 / 133 / 26 / 134 |
| One rescored low-confidence candidate | .647619 | +.001686 | .5231 | .8500 | .3404 | .5747 | — | 64 / 124 / 24 / 136 |
| Presence veto | .648910 | +.002977 | .5296 | .8375 | .3670 | .5833 | — | 69 / 119 / 26 / 134 |
| Veto plus rescue | .650602 | +.004669 | .5294 | .8438 | .3617 | .5833 | — | 68 / 120 / 25 / 135 |

Bounded aggregation ranks by lesion presence times square-root detector confidence.
It pools at most two boxes with mutual IoU below .25, with the secondary box
contributing at most one quarter of the remaining score. The paired patient
bootstrap interval for Δ F1 was [−.04745, +.01110]. The combination’s interval
was [−.00679, +.01625]. These intervals resample paired out-of-fold decisions.
The combination recovered one malignant call and lost another. The rescued
box had IoU .429. The rule variants emit binary decisions and have no continuous
score for ROC AUC. The original pipeline remains selected.

The archived low-confidence run used up to 300 post-NMS boxes, ranked the
sub-.01 subset by detector confidence, geometry and local intensity, and
evaluated one extra frozen-B4 crop per mammogram. It selected an IoU ≥.50
match in 1 of the 19 previously diagnosed cases. The CPU replay reproduced
all 348 archived decisions for each ablation. Cached pre-NMS tensors were
not recovered, so this replay does not evaluate a new pre-NMS intervention.

## Reproduce or resume

Private materializations are under `/workspace/ankh-proposal-private`.
Restore the 8 `train_*.npz`, 15 `dev_*.npz`, `head_presence.npz`,
`head_pathology.npz`, `low_ranker.npz` and archived case/candidate CSVs
from the Drive run folder. The
[reproduction notebook](notebooks/proposal_correction.ipynb) identifies
the original `manifest.csv` and `dev.csv`. The two CPU evaluation commands
read the cache and can be rerun after interruption without regenerating images.

```bash
OPENBLAS_NUM_THREADS=1 python scripts/proposal_correction/aggregate_cached.py \
  /workspace/ankh-proposal-private --output experiments/results/proposal_correction/bounded_aggregation.json
OPENBLAS_NUM_THREADS=1 python scripts/proposal_correction/aggregate_cached.py \
  /workspace/ankh-proposal-private --replay-rescue --output experiments/results/proposal_correction/rescue_replay.json
```

For interrupted feature extraction, cd into the scoped inputs directory with its
existing archives, manifests, baseline cache and original checkpoints, then run
`PYTHONPATH="${ANKH_REPO}" python "${ANKH_REPO}/scripts/proposal_correction/proposal_run.py"`.
The extractor skips existing shard paths. The notebook gives the required staging
layout. The archived low-confidence source is
[scripts/proposal_correction/low_score.py](scripts/proposal_correction/low_score.py).

## Experimental single-image inference

Run from the PR checkout with the original checkpoints and restored heads.
The default output is the continuous score components. The optional binary
decision requires two thresholds fitted on a separate calibration partition.
The development fold thresholds are specific to their folds.

```bash
export PYTHONPATH="$PWD:$PWD/vision"
python -m vision.proposal_inference --image "$ANKH_IMAGE" \
  --yolo "$ANKH_MODELS/detector_best.pt" --b4 "$ANKH_MODELS/classifier_best.pt" \
  --heads "$ANKH_CACHE"
```

## C–E | Staged entry points and resume

The Cloud executor exposes no CUDA device. The only located native training
archive covers 192 images. The frozen manifest has 2,038 eligible training
mammograms after excluding the known incomplete image. The detector and
independent mammogram runners reject subset input. Neither C, D nor E has a
new trained checkpoint or measured score. Their CUDA paths are unverified.

Run from the PR checkout in the authorized Colab runtime using the locked
project dependencies and Ultralytics 8.4.203. Set `ANKH_DATA` to the directory
containing the existing scoped inputs, `ANKH_MODELS` to the original checkpoint
directory, `ANKH_CACHE` to the restored December 2 shard directory and
`ANKH_RUNS` to a persistent authorized output directory. The full native
inputs for C and E must follow `native-train/<UID>/<filename>` and have an
associated `full-native-fingerprints.json` with existing per-image hashes and
the same schema as the scoped archive. The original full native images and
their fingerprints still need recovery.

```bash
export PYTHONPATH="$PWD:$PWD/vision"

# Coverage check on the full roster before training.
python -m vision.sustained_detector --coverage-only \
  --manifest "$ANKH_DATA/manifest.csv" --corrected "$ANKH_DATA/validation_manifest_v2.csv" \
  --native-train-fingerprints "$ANKH_DATA/full-native-fingerprints.json" \
  --excluded-source-rows "$ANKH_DATA/excluded_source_rows.json"

# C. Reissue unchanged to resume v8s/weights/resume.pt and unfinished evaluation.
python -u -m vision.sustained_detector \
  --manifest "$ANKH_DATA/manifest.csv" --corrected "$ANKH_DATA/validation_manifest_v2.csv" \
  --native-train-fingerprints "$ANKH_DATA/full-native-fingerprints.json" \
  --excluded-source-rows "$ANKH_DATA/excluded_source_rows.json" \
  --raw-train "$ANKH_DATA/native-train" --native-dev-archive "$ANKH_DATA/detector-transfer.zip" \
  --yolo "$ANKH_MODELS/detector_best.pt" --b4 "$ANKH_MODELS/classifier_best.pt" \
  --epochs 75 --out "$ANKH_RUNS/yolov8s-full-patches"

# D. Reissue unchanged to resume last.pt.
python -u -m vision.train_proposal_b4 \
  --archive "$ANKH_DATA/scoped-crops.zip" --native-train-archive "$ANKH_DATA/train.zip" \
  --native-dev-archive "$ANKH_DATA/detector-transfer.zip" \
  --manifest "$ANKH_DATA/manifest.csv" --corrected "$ANKH_DATA/validation_manifest_v2.csv" \
  --cache "$ANKH_CACHE" --b4 "$ANKH_MODELS/classifier_best.pt" \
  --epochs 30 --out "$ANKH_RUNS/proposal-b4"

# E. Reissue unchanged to resume last.pt.
python -u -m vision.train_full_mammogram_b4 \
  --manifest "$ANKH_DATA/manifest.csv" --corrected "$ANKH_DATA/validation_manifest_v2.csv" \
  --native-train-fingerprints "$ANKH_DATA/full-native-fingerprints.json" \
  --excluded-source-rows "$ANKH_DATA/excluded_source_rows.json" \
  --raw-train "$ANKH_DATA/native-train" --native-dev-archive "$ANKH_DATA/detector-transfer.zip" \
  --b4 "$ANKH_MODELS/classifier_best.pt" --epochs 30 --out "$ANKH_RUNS/full-mammogram-b4"
```

C uses the original YOLOv8s initialization, a 75-epoch cap and patch-validation
early stopping with patience 15. It increases small calcification views and
balances the targeted lesion views before geometry filtering. Hard negatives
are tissue-containing detector proposals with annotation clearance. Full-image
labels provide fallback coverage when lesion windows cannot preserve all
intersecting annotations. Final model selection compares saved checkpoints by
whole-mammogram AP50–95, then detection F1. Checkpoint-level full development
metrics are written to `metrics.json` as evaluation proceeds.

D uses all verified annotated crops, 196 matched detector crops and 287
annotation-relative background crops. The three-class head and last B4
blocks train jointly. It selects by annotated-crop F1 and also reports
matched proposal, background and full mammogram results. E initializes from
B4, replaces the output head, and trains on whole images with mammogram
labels independently of YOLO. It selects by development AUC and reports
metrics at .50. Stage E remains experimental.

Next action is to run D using the existing scoped native archives and an
authorized CUDA runtime. Recover the full native training images for C and E.
Locate the pre-NMS cache before any further Phase B evaluation. All targets
remain open. Original development anchors are detector F1 .2040, B4 crop
F1 .7268 and mammogram F1 .645933.
