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

## Open work

- **B** — Restore the pre-NMS cache or locate its persistent run and evaluate a
  bounded proposal rescoring change with localization matching. The archived
  run regenerated post-NMS proposals. There is no promoted live inference rule.
- **C** — The Cloud executor exposes no CUDA device. The scoped archive contains
  192 native training mammograms, insufficient for the requested full run.
  Recover the full native training split in the authorized Colab runtime.
  Prefer YOLOv8s initialization given the P2 pilot's .0794 localization F1
  versus .2040 for the original detector. The historical
  [P2 commands](experiments/IMAGING_GPU_INPUT_RECOVERY_2026_11_30.md)
  are only suitable for the old six-epoch pilot, which was not repeated.
- **D** — Recover native proposal crops in Colab, add matched proposals to the
  2,375 annotated training crops, and train against the 405 annotated development
  crops plus a separate proposal evaluation. The historical staged runner used
  a different intervention. No new crop metric or checkpoint exists.
- **E** — Train and evaluate a detector-independent B4 model on the same
  development patients after staging eligible native training images. No
  detector-independent scores exist.

Targets remain open. Phase C requires complete native inputs and an authorized
GPU runtime. Phases D and E also require training code and execution.
