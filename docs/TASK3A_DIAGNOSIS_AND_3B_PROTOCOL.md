# Task 3A diagnosis and Task 3B prepared experiment

**2026-11-15 — prepared, not executed on GPU. Mammography only.**
The selected first experiment is **full-image plus tiled inference using the original
YOLOv8s and EfficientNet-B4 weights**. It has zero training epochs. It tests the
resolution hypothesis before spending compute on another training run. No performance
improvement is claimed yet. F1 ≥ 0.89 remains aspirational, not a clinical-readiness criterion.

## Source and software baseline

Latest `main` was fetched at `ef97416a9c1996c5281fdfc3a4979f12f69b1b6b`.
[PR #10](https://github.com/omarrelhamy/ankh-breast-cancer/pull/10) remained open,
unmerged, with no submitted human reviews. Linux and Windows checks passed. Its code
changes were inspected: packaging/import/configuration changes preserve the trained
model functions. This experiment branches from its head `ab2b675284baba1a9cba6360c17f5fad6b490006`.
The experiment PR is stacked against `chore/python-uv-migration` to isolate the diff;
merge #10 through normal review before retargeting this PR to main. Neither PR is auto-merged.

## Evidence inspected and actual diagnosis

Drive reads used the connected account. Only aggregate historical holdout results were
read to verify the user's recorded numbers; no holdout images, per-image holdout
predictions or evaluator executions were used. Experiment choices and gates below
are based on development evidence. Original artifacts remain unchanged.

| Evidence | Verified finding | Implication |
| --- | --- | --- |
| [B4 training log](https://drive.google.com/file/d/1QKxgeVypeXP2sJ-9_Ba2QT5eUQ49HkCE/view) and [settings](https://drive.google.com/file/d/1JszbyRZJv3bgd7p0CAly5ROW3h06KfmG/view) | 1,400 benign / 975 malignant training crops; focal gamma 2, alpha ≈ .589; AdamW lr 1e-4, 30-epoch cap, patience 8, seed 42. Best epoch 9, stopped 17. Later training loss fell without sustained validation improvement. | Imbalance is moderate and already addressed by focal weighting. Neither more epochs nor stacking weighted sampling onto focal loss is justified automatically. |
| [Detector settings](https://drive.google.com/file/d/1srnoHW5ROsFzyg094Gb84D4IyBfZbjde/view) | 50 historical epochs, imgsz 1024, batch 8, seed 42, AdamW lr .002; mosaic 1, scale .3, horizontal flip .5, HSV value .2, no hue/saturation or vertical flip. | Scale and resampling deserve investigation; no evidence a larger backbone alone solves small-lesion misses. |
| [Saved B4 validation probabilities](https://drive.google.com/file/d/19_jVxX7CxasX8vUu0cCVa98AYZPFYisE/view) | Replayed 405 rows: binary malignant F1 .726790450928382, AUC .8350187734668335; TN165/FP70/FN33/TP137 at .44. | Exactly reproduces the saved crop metric without model execution; does not establish pipeline performance. |
| [Validation confusion/ROC/PR figure](https://drive.google.com/file/d/1FeX8eyrl4BwCeBMOMjJRUCkM_BOgXh3u/view) and [subtype/error record](https://drive.google.com/file/d/1UkQVLnnz-6YcB-qmFDqNHzy0Bd9YK1RR/view) | B4 calcifications: F1 .6821, AUC .7984, FP36/FN19, n197; masses: F1 .7647, AUC .8683, FP34/FN14, n208. | Classification is also weaker on calcifications. PR curves show the sensitivity/precision tradeoff; a threshold change cannot repair all ranking errors. |
| Same saved probabilities, replayed with new metric utility | Brier .1750761; 10 equal-width-bin ECE .1012564. Subgroup ECE calc .08127, mass .17161. | Descriptive calibration signal, not a calibration experiment or cross-subgroup ranking: ECE depends on binning and sample size. No probability calibration was fitted. |
| [Saved proposal analysis](https://drive.google.com/file/d/1UkQVLnnz-6YcB-qmFDqNHzy0Bd9YK1RR/view) | Original-resolution top-10 proposals at confidence .05, IoU .5 matched 42/197 calcifications (21.32%) vs 123/208 masses (59.13%); 1,084 unmatched proposals / 355 mammograms (3.054/image). At .01: 66 calc, 140 mass, 2,921 unmatched proposals. | Localization is the first target. Lowering confidence trades missed lesions for many more regions. These are capped pipeline proposals, not native YOLO AP counts. |
| [Localization error breakdown](https://drive.google.com/file/d/1kLKERXavXvlwydAf1joJtqS5s2D4_eGh/view) | Of 127 calibrated validation image FPs, 88 had no malignant prediction overlapping an annotated box at IoU .5; 39 had at least one match. | Localization and classification errors coexist. These are screening categories, not causal attribution; missing annotations can make unmatched boxes appear false. |
| [Rejected YOLO trial](https://drive.google.com/file/d/1X6bwPcOmaf2sPKnahbNuJIXmY3lwi5Ys/view) | Five epochs, 440.1 T4 seconds. Native mAP50 .295645→.294575; calibrated pipeline F1 .644860→.600000, FP127→131, FN25→37. | Do not repeat the same low-LR fine-tuning recipe or assume more training helps. Original detector retained. |
| [ResNet comparison report](https://drive.google.com/file/d/1ttwC0musI1yBX7ba9bTqFB8Ar_NjO_J_/view) | Crop F1 .726790→.754717; AUC .835019→.857297. Matched cached-proposal pipeline F1 .630208→.631300; FN42→44; AUC .705713→.692293. Patient-bootstrap crop F1 difference interval included zero. | Better annotated-crop scores did not produce meaningful pipeline benefit. No basis to declare architectural superiority. |
| [Screened preparation QA](https://drive.google.com/file/d/1r3eOtcR0ycdfpBM66r7e0C34Apv0qT8B/view) | Manifest identity and patient isolation passed; 80 resized-mask cases screened, 19 gray-level flags resolved without confirmed corruption; one unusable mask excluded. No radiologist approval. | Annotation limitations remain. Do not relabel or delete examples merely because a model disagrees. |

Preprocessing inspected in source: grayscale → CLAHE once; prepared detector longest
side 1536, model input 1024; classifier padded lesion context .10/minimum 64 pixels,
pad-to-square and 380px resize with ImageNet normalization. Classifier augmentation
uses flips, rotation ±15° and brightness/contrast jitter .2. Small calcification detail
may be lost during resizing, but this is a hypothesis, not a demonstrated cause.
Existing crop rounding/resampling also matters: archived regenerated control pipeline
F1 .641686 differs from the historical unrounded .644860 at the same .36 threshold.

The validation charts and saved errors were inspected; this session did not independently
adjudicate raw lesion images with an expert, rerun original training, or verify annotations
pixel by pixel. Detector misses, classifier error and annotation ambiguity cannot be
fully separated causally from these aggregate records.

### Historical results verified, not optimized against

The [saved final JSON](https://drive.google.com/file/d/1_hR8NGw6Uwr_mYbcYxRh3iSolI5rHs3T/view)
agrees with the repository: B4 F1 .6809079/AUC .8059447; detector F1 .2120375/mAP50
.2722140; complete pipeline F1 .6283525/AUC .6965840. They remain historical only.
Validation B4 .7268/.8350 and ResNet .7547/.8573 agree with saved comparison evidence.
No historical threshold or metric has been replaced by this work.

### The published .89 comparison is unresolved

The user confirmed the exact paper has not been supplied. Its dataset, binary vs
macro F1, task, evaluation unit, positive class, split/patient isolation, preprocessing,
model selection, and uncertainty therefore cannot be verified. Do not claim the cited
result is comparable, or infer that a local F1 .89 would imply clinical readiness.
Before comparison obtain the DOI/title and fill those fields. The existing literature
review already distinguishes mass ROI classification, whole-image AUC, and two-view
cross-validation; those numbers are not interchangeable.

## Ranked opportunities and bounded experiment cards

Costs below are **planning estimates**, not measured ANKH runs, on a 16 GB T4-class
GPU. Dollar cost depends on the provider; none is promised. Existing validation has
been used repeatedly for selection, so all future development results are optimistic.
No new final performance claim will use the old holdout; an independent patient-isolated
cohort with compatible pathology endpoints, licensed access and predeclared evaluation
must be established before a later training program intended to support such a claim.

All cards preserve the cleaned manifest, use only train/val development partitions,
and compare on identical cases. Only card 1 is implemented/prepared in this session.

| Rank | Hypothesis / exact change and rationale | Comparison, data and unit | Metrics and cost | Risks, stop and acceptance |
| --- | --- | --- | --- | --- |
| **1 — selected** | Full-image plus 1024px tiles, 25% overlap, global NMS .7; fixed weights. Less downsampling may recover calcifications. Supported as a small-object technique by SAHI [1], not yet mammography evidence. | Original YOLO+B4 vs same models with tiled proposals; zero training; 355 original val mammograms, 405 lesion annotations, 183 patients. | Primary calc lesion recall at IoU .5; pipeline F1/sensitivity/specificity and unmatched boxes/image guardrails; AUC/AP, Brier/ECE, latency/memory. **0 train GPU-hours; ~0.25–1 inference GPU-hour**, hard 90 min/session budget between pairs. | Truncated context, duplicate/more proposals, domain shift and latency. Max64 passes/image, no silent fallback. Gates defined below; reject/inconclusive if incomplete or any gate fails. |
| 2 | Audit crop geometry and lesion-size strata before changing learning. Compare raw-normalized boxes, prepared crops and fixed .10 context; quantify resize/rounding loss. No relabeling without expert review. | Existing GT crops vs original-image-derived crops, same train/val manifest; lesion units and paired mammograms. | Geometry agreement, subtype/size recall, crop F1/AUC and pipeline F1. CPU audit plus ~0.1–0.5 inference GPU-hour. | Reviewer effort and incomplete masks; stop on manifest/coordinate mismatch. Accept a later crop change only with ≥.01 pipeline F1 gain and no extra image FP under matched geometry. No medical annotation claim. |
| 3 | If tiling supports scale hypothesis, one scale-aware YOLO training trial: 1536 input, batch2/accumulation matched effective batch, same initialization, fixed augmentation, ≤10epochs/patience3. | Historical-weight control vs new separately checkpointed detector, original train images and unchanged val; lesions and mammograms. | Calc recall, native mAP50/50:95 plus fixed-protocol pipeline and unmatched boxes/image. ~1–3 GPU-hours; high memory cost. | OOM, scale/context shift, already rejected generic fine-tune. Stop on OOM/budget or no val improvement3epochs. Accept calc recall +.05 and pipeline F1 +.01 without FP increase; independent final protocol required before launching a claim-driven training study. |
| 4 | One B4 refinement only if residual classification errors dominate: initialize saved B4 in a new run, LR1e-5, no frozen epochs, ≤10epochs/patience3; keep loss, sampling and augmentation fixed. | Saved B4 vs new B4 on 2375 train /405 val crops, then paired original proposals. | Crop AUC/F1, subtype recall, calibration; pipeline F1/FP and latency. ~0.3–1 GPU-hour. | Overfitting, initialization confound and no end-to-end gain. Stop at budget/patience; accept only crop AUC improvement plus pipeline F1 ≥+.01, FP not increased. Changing sampler and loss simultaneously would confound attribution. |
| 5 | Fit a simple probability calibration or image aggregator using patient-disjoint internal development folds, then freeze it before remaining development evaluation. Addresses max aggregation/miscalibration rather than architecture. | Uncalibrated control vs fitted calibrator; train-derived development folds, existing val for exploratory reporting only; mammograms/patients. | Brier, calibration slope/intercept, ECE with bins, sensitivity/specificity, FP/image, F1. Mostly CPU; cached predictions, <0.1 GPU-hour if cached. | Leakage, few patients, biased old validation. Stop without adequate patient folds; accept lower Brier without sensitivity drop >.02 or more FP at a prespecified point. No threshold fit to test labels. |
| 6 | Consider DenseNet121, domain-specific pretraining, or another detector only after data/scale investigations. One model/change at a time, matched training budget; no broad architecture sweep. | Original architecture, unchanged development patients, crop and pipeline units. | Discrimination, calibration, native detection metrics, end-to-end gain, memory/latency; ~1–4 GPU-hours/model, uncertain. | Additional search bias, incompatible labels/pretraining, implementation cost. Stop at one bounded trial; require end-to-end benefit ≥.01 F1 with no additional FP. No justification yet to implement. |

[1] Akyon, Altinuc, Temizel. *Slicing Aided Hyper Inference and Fine-tuning for Small
Object Detection*, ICIP 2022. https://arxiv.org/abs/2202.06934 ;
https://doi.org/10.1109/ICIP46576.2022.9897990 . Its inference experiments use aerial
VisDrone/xView imagery; transferring that idea is a hypothesis, not a mammography
performance guarantee. We implement a small adapter using existing dependencies,
not the SAHI library or its full algorithm. No claimed AP gain is transferred to ANKH.

## Selected protocol, frozen before execution

Experiment ID: `3b_tiled_validation_v1`.

- **Training data/command/epochs:** none. Both historical checkpoints remain read-only.
  No training command is appropriate for this inference experiment; the existing
  `ankh-train-detector`/`ankh-train-classifier` are deliberately not invoked. A separate
  training proposal would need its own configuration, initialization hash and approval.
- **Validation:** only original JPEGs selected by `split == val` in the exact cleaned
  manifest. All-split metadata is read to check patient/image isolation; test pixels
  are never read. Expected counts are checked. Source hashes and dimensions are verified;
  exact duplicate bytes within val are rejected. This does not establish absence of
  near-duplicates across partitions; the existing split audit remains provenance.
- **Baseline:** original YOLO full-image call at imgsz1024/proposal confidence .01,
  original B4. **Candidate:** same full-image call plus tiles; shift boxes into original
  coordinates, clip, stable cross-pass NMS .7, then existing top10 cap. Tile size1024,
  overlap.25. At most64 passes/image, processed serially (batch1).
- **Both arms:** full-image CLAHE exactly once before slicing; identical existing B4
  padded crops/transforms; retain exported detector confidence ≥.05; image malignancy
  score=max retained crop probability (0 for none), fixed image threshold .36. No grid,
  calibration fitting, augmentation at inference, checkpoint update or threshold search.
- **Protocol precision:** both use the existing JSON-rounded boxes/probabilities.
  These newly paired outputs are not exact reproduction of the archived unrounded
  wrapper. Baseline must be regenerated alongside candidate; do not subtract historical
  .6449 from a candidate number and call it an improvement. Component crop discrimination
  is unchanged by construction; report new detector crops separately.
- **Primary endpoint:** calcification lesion recall at IoU≥.5 with confidence-ordered
  one-to-one matching. Duplicate unmatched boxes count toward burden. Also report mass
  recall and all-lesion recall, unmatched proposals/image (not clinically adjudicated
  healthy false alarms), and mammogram sensitivity/specificity/F1/AUC/average precision,
  confusion counts, no-detection malignant images, Brier,10-bin ECE/reliability/ROC/PR
  curve coordinates, mean/p95 wall latency and peak allocated GPU memory.
- **Not reported as native mAP:** capped, merged proposal recall is not Ultralytics AP.
  Native detector AP would require a separately labeled protocol; do not relabel these
  metrics as mAP or patient diagnosis. Sensitivity/specificity here are mammogram-label
  outcomes within a lesion-enriched dataset, not screening population estimates.
- **Uncertainty:**1000 paired patient-cluster bootstrap resamples, seed42, frozen threshold;
  report percentile95% interval for pipeline F1 difference. Repeated selection bias is
  not removed. One seed/no replication gives no robust superiority claim.
- **Acceptance gates:** calc recall +.05 absolute; pipeline F1 +.01 absolute;
  image FP count no increase; sensitivity drop ≤.02; unmatched proposals/image ≤1.1×
  baseline; mean end-to-end latency ≤8× baseline. All gates must pass on all355 images.
  Passing means only “candidate for further validation,” never automatic promotion.
  An interval spanning zero makes evidence inconclusive even if the other numerical gates pass; the code enforces a positive lower bound.
- **Stopping:** fail closed on missing/hash-mismatched weights, manifest leakage,
  coordinates, missing original images, duplicate val bytes or pass budget. GPU unavailable
  produces an error, never silent CPU fallback. OOM/determinism errors stop the process;
  preserve completed pairs and diagnose before any config change.90min/session budget
  stops between pairs; one pair may extend beyond it. No automatic retry/sweep follows.
- **Compute estimate:**0.25–1GPU-hour is a planning range extrapolated from archived
  whole-pipeline timing (~.53sec/image on a T4) with uncertain tile multiplicity and
  classifier overhead. Preflight prints actual pass counts; no T4 smoke or timing was
  measured this session. Expect serial inference to fit16GB, but verify peak memory
  before claiming this. Raw JPEG/manifest I/O is additional CPU time. No training costs.

## Artifacts, resume and boundaries

Outputs go only to a new private `local/experiments/...` or mounted Drive run folder:
`identity.json`, `runtime.json`, `progress.jsonl`, `pairs/<uid>.json`, `status.json`, and
`metrics.json` after every pair is complete. These include identifiers and belong in
private storage, never Git. Only aggregate evidence/docs and synthetic tests are committed.

No new model checkpoint is produced: the original `best.pt` fingerprints must match
`vision.baseline.CHECKPOINTS`. The resumable equivalent is an atomic paired prediction
record. An interruption mid-pair reruns that pair; completed pairs are reused. Explicit
`--resume` requires unchanged config bytes, code, lock, Python/packages, manifest,
weights, validation image bytes, settings and device; GPU runtime identity is also checked.
Run only one writer per output directory. Do not switch CPU/CUDA environments mid-run.
Copy/resume the private output after a Colab reset using the identical Git revision,
config and environment. Runtime/driver differences can still affect numerical reproducibility.
Partial output is never accepted and never gets a completed metrics report.

See [commands, implementation and learning handoff](TASK3_LEARNING_HANDOFF.md).
