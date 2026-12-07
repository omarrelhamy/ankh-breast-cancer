# Imaging model-selection recovery — 23 November 2026

**Incomplete: existing B4 run interrupted at epoch 14; GPU connected, Drive reconnection blocked by automatic approval review.** PR #21; Issues #15/#23; deadline 26 November. No new model inference/training or holdout access in this recovery turn.

## Verified evidence and disposition

Downloaded and deserialized the existing trusted `last.pt` and `best.pt` on CPU for inspection only. Independently hashed their complete bytes. This inspection used local Torch 2.15.0+cpu, not the locked training environment, and does not establish current CUDA execution.

- Last checkpoint: epoch 14, bad epochs 5, patience 8, maximum 30 epochs. **Interrupted, not completed or early-stopped.** Resume begins at epoch 15; no new training claim is needed.
- Optimizer, cosine scheduler, AMP scaler, Python/NumPy/Torch/CUDA RNG state and 14-epoch history are present.
- Best checkpoint matches epoch 9: stored selected-threshold F1 0.7263157894736842, AUC 0.8292615769712139; threshold 0.43999999999999995. This is a stored training metric, not a freshly completed fixed-.44 paired evaluation.
- Run identity hash matches checkpoint data identity and saved exclusive claim: `3086905e6345e6eee56a78eddb8e491d422347f0efb9a8a9ed2215669f12d157`.
- Saved config hashes to `d2044c4f5ee640c8c42a0c014349bbfbe974a7bca6c2222db936d04b0fcf5aca`; source `2e0cca40d80511967f34c1a006ce07aa398cb3e5`, Python 3.11.17, Torch 2.14.1+cu130, torchvision 0.29.1+cu130, NumPy 2.4.6, pandas 3.1.1, OpenCV 5.0.0.93.
- Saved strict preflight passed on 2375 train / 405 validation crops; identity records no cross-split exact-byte or identical-pixel duplicates. Independently rechecked train/validation patient disjointness from the saved lineage. Raw development pixels have not been re-audited in this new runtime.
- Folder inventory contains neither `training_complete.json` nor `comparison.json`. The Colab page was disconnected; after one reload/reconnect a fresh GPU backend connected. No live process inspection inside the old runtime was possible. Historical notebook outputs are not current execution evidence.
- Original YOLOv8s + original B4 remain the **provisional retained pipeline**. Tiling is rejected. The classifier selection/final freeze is still outstanding; do not close Issues #15/#23 as completed.

## Separate endpoints

| Protocol / endpoint | F1 | AUC | Accuracy | Status |
| --- | ---: | ---: | ---: | --- |
| Original B4, 405 annotated development crops, fixed .44 | 0.726790450928382 | 0.8350187734668335 | 0.745679012345679 | Independently recomputed from saved baseline probabilities |
| Regularized B4, best stored epoch 9 metric, selected threshold ~.44 | 0.7263157894736842 | 0.8292615769712139 | 0.743209876543210 | Training checkpoint metric only; paired comparison pending |
| ResNet-50, historical 405-crop comparison | 0.754717 | 0.8573 | Not independently recomputed here | Historical comparator; no new run |
| Historical cached-proposal B4 / ResNet pipeline | 0.6302 / 0.6313 | 0.7057 / 0.6923 | Not recomputed here | Separate historical 355-UID protocol |
| Original pipeline, corrected 348-mammogram development cohort | 0.645933014354067 | 0.711502659574468 | 0.574712643678161 | Completed saved GPU result |
| Tiled pipeline, same corrected cohort | 0.632000 | 0.6627327127659575 | 0.471264367816092 | Rejected; fails 5/7 preregistered gates |

DA Section 04 of `da1-breast-cancer-detection 2.pdf` specifies a defined classifier accuracy/F1 baseline, with >85% as an example on hidden validation. The immediate >=80%, ideally >85%, development research goal is **not achieved by the verified evidence**. Development selection scores do not establish hidden/external validation performance. The already-used final holdout remains closed; none of the above is a new holdout claim.

## Error diagnosis and additional-experiment decision

Original crop confusion: TN165 / FP70 / FN33 / TP137. Calcification F1 0.6820809248554913, AUC 0.7984270631329455, recall 0.7564102564102564 (n197); mass F1 0.7647058823529411, AUC 0.8682533733133433, recall 0.8478260869565217 (n208).

Regularized training loss falls from 0.059795 at epoch 9 to 0.051288 at epoch 14 while validation loss rises from 0.062086 at epoch 5 to 0.072513 at epoch 14. This is consistent with continued overfitting, but does not identify its cause or prove that the final trial must fail. Do not truncate the authorized stopping protocol based on this observation.

Tiling increases image FP123→182 and unmatched proposals/image 3.0115→9.5402 while retained calcification localization falls 42/197→21/197. The saved paired error review records 62 new image false positives, 24 recovered image true positives, and 24 calcification-localization losses; 63 baseline-correct/tiled-wrong versus 27 baseline-wrong/tiled-correct. These categories overlap. Six annotated development examples already exist privately; no regeneration is required. Top-proposal competition is a plausible explanation, not an established causal result.

**No additional experiment launched.** The current controlled classifier run and paired uncertainty/gates are incomplete; there is insufficient evidence to choose a scientifically justified next bounded intervention. No sweep, threshold search or holdout reuse.

## Exact checkpoint identities

| Artifact | SHA256 |
| --- | --- |
| Original detector | `108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5` |
| Original B4 | `7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa` |
| Candidate best.pt | `fb78cc22fb5e0a8c6decf0dde8f0ed280e413625df621850a63d3de99b361371` |
| Candidate last.pt, epoch 14 | `dbd0705ea5c68399eca4763bc0f6256d13d2e24bcc3d846e050b3be75b4eb6b2` |
| Baseline saved predictions | `7a9f97300adc12b915cdd389d65754c009ffe1d666535c07caf9cb37d50fa337` |
| Full tiled paired metrics | `b14a7418fdd117df901f1b80fa9bd09553692511b6f81f23bee54f836d4f1044` |

The original checkpoint hashes are preserved from verified prior execution; this turn independently rehashed the two candidate checkpoints and saved predictions/full paired metrics. Original weights have not been rehashed through the new Colab mount.

## Provisional reproducible inference contract

This records the retained baseline behavior while selection is unfinished. It does **not** promote the candidate or change the historical holdout contract.

- Source: `2e0cca40d80511967f34c1a006ce07aa398cb3e5`; locked GPU environment above. `vision/pipeline.py` SHA256 `10debe46b309c9b419a513122c0abaf65ac28cff5322e3c5e6c452dce89c9220`; `cls_utils.py` `ea14d09dfaa8e0877a90d7375b890621ffc3ed54d14528a504c2a6118d564b6c`; `common.py` `2ff2d77e01af71d45f56e090b1eff10868ae867aa794f355eeb0cd7241086a90`.
- Original YOLO/B4 paths remain `detector/yolov8s_baseline_v1/weights/best.pt` and `classifier/efficientnet_b4_baseline_v1/best.pt` under the project root; require the hashes above.
- Read original full-resolution image as uint8 grayscale. CLAHE clip 2.0, grid 8×8; replicate three channels for YOLO, imgsz1024, proposal conf .01. Use original full-image detector, no tiling.
- Retain the top10 proposals by detector confidence; filter exported rounded4 confidence >=.05 for the measured mammogram score. Source uses Ultralytics NMS defaults (archived .7 IoU, max_det300); preserve the locked version.
- Classify crops from enhanced full-resolution pixels using unrounded boxes; pad10%, minimum64, floor/ceil and clip to bounds, RGB conversion, centered black square padding, resize380 bilinear and ImageNet normalization. EfficientNet-B4 dropout .4, sigmoid scalar; class order benign=0/malignant=1.
- The annotated-crop comparison threshold is **.44**. The corrected-cohort mammogram operating point is **.36**; the experiment sets `pipe.threshold=.36` without modifying checkpoint bytes. Generic CLI defaults (.10 proposal confidence and checkpoint .44 threshold) do not reproduce that score.
- Mammogram probability is max rounded4 probability among retained proposals, default0 for binary evaluation; classify >=.36. Truth is any malignant annotated lesion among canonical same-patient mammogram aliases. Preserve all405 lesion crop labels and 348-image grouping.
- Schema remains1.0. Empty detections mean `no_lesion_detected`, never absence of cancer.
- Original manifest `c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925`; corrected development manifest `5f641d2cd7a73d25d15ab4aedd30653685fbc9db7cf12a5c9489723937b3fded`. Never run these recovery commands on the final holdout.

## Blocker and guarded continuation

Automatic approval review rejected the existing notebook's **Connect to Google Drive** action because notebook code receives broad Drive read/modify access. This is a mount-permission block, not current GPU quota, bot detection, or a missing checkpoint. Explicit approval of that scope is required. No workaround attempted.

Once authorized: restore the exact saved source/env and input paths, verify current hashes/identity and absence of an active matching training process, then invoke the existing orchestrator's classifier stage. It stages only development crops, retains the saved config, and adds `--resume` when the claim exists. The maintained wrapper re-audits inputs and rejects identity/runtime drift. If fitting has actually completed, use evaluate only; never start another claim or synthesize a completion marker.

The required result remains fixed-.44 paired F1/AUC/precision/recall, calcification subgroup and 1000 paired patient-bootstrap replicates. Only if all preregistered gates pass may the candidate proceed to development full-pipeline validation. A historical ResNet score alone cannot replace that process.

## Verification and evidence

Artifact checks passed: identity/config/checkpoint correspondence, train/validation patient disjointness from saved lineage, baseline confusion/F1/AUC/accuracy/subtype recomputation, and aggregate tiled summary equality against full hashed metrics. No code changed; model tests were not rerun this turn. Previously recorded 42 GPU tests remain historical evidence.

[Machine-readable aggregate audit](imaging_recovery_2026_11_23.json) · [Private run evidence](https://drive.google.com/drive/folders/1J5FQEOhSJDwWLA1acOgHuMykFBNwnpCS) · [Existing notebook](https://colab.research.google.com/drive/1KVceoM5ii-JCXK-bcRx4U4HIXR7BdoaS).
