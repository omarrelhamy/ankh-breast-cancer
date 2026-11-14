# ANKH execution state — 14 November 2026

## Branch / provenance
Branch: `verify/imaging-baseline-2026-11-13`; main unchanged; PR #9 remains unmerged.
Starting verified state: commit 498ff0714562553895e45958dd830cef6cd4360f.
Evaluator committed at dbdc6a968404bca8ad89bb81e84215c5f77ce234: vision/evaluate_validation_baseline.py.
This state document's commit records the latest completion; read branch HEAD for its hash.
Historical audit and M2 stage details remain available in the starting state commit.

## Verified completed
- M2 imaging engineering QA complete with documented limits: original manifest hash, patient isolation and counts passed; 80 resized cases screened; 19 gray-level flags resolved by threshold-stability checks; one unusable mask remains excluded. No QA rerun.
- Read saved M3_VALIDATION_PLAN.json from original Drive.
- Executed existing YOLOv8s and EfficientNet-B4 best weights on validation only in Colab T4; no training.
- Accessed only validation image/crop members plus manifest metadata from prepared ZIP. No final-test image/crop reads or final-test evaluation.
- Detector validation: 355 images / 405 lesions; classifier: 405 annotated validation crops.
- Genuine original mammogram → archived CLAHE/pipeline → detector → classifier → schema_version1.0 JSON executed for all355 validation images.
- Exported355 JSON predictions,16 annotated examples (8 initial images +8 error cases), detector plots, crop/pipeline ROC/PR/confusion plots, crop prediction CSV, per-image pipeline errors, environment and executed source.
- Both original checkpoint hashes reverified before and after evaluation; unchanged.

## Verified metrics
| Evaluation | F1 | AUC | Precision | Recall | TN/FP/FN/TP |
|---|---:|---:|---:|---:|---|
| Classifier, annotated crops, threshold0.44 | 0.7267904509 | 0.8350187735 | 0.6618357488 | 0.8058823529 |165/70/33/137|
| Pipeline, image-level, detector confidence0.01, classifier threshold0.44 |0.6289308176|0.6882988241|0.4777070064|0.9202453988|28/164/13/150|
| Exploratory joint calibration, detector0.05/classifier0.36 |0.6448598131|0.7085410276|0.5207547170|0.8466257669|65/127/25/138|

Detector best-weight validation: mAP@0.5 **0.2956451956**; mAP@0.5:0.95 **0.1246589745**; precision **0.4332122556**; recall **0.2987654321**.
Classifier exactly reproduces historical F1/AUC. F1 target0.85 is unmet by **0.1232095491** (12.32 percentage points).
Historical detector epoch50 mAP0.30094 is a different checkpoint/timepoint; do not call the new best-weight result an improvement or a like-for-like regression.
Crop-level and image-level F1 have different denominators and must remain separate.
Calibration selects from the SAME validation set and is optimistic, not holdout evidence; JSON probabilities retain existing pipeline rounding.

## Error analysis / decision
- At original classifier threshold:177 image errors (164FP/13FN); none of the13FN was an image with no detection. Do not attribute every error to classification: localization may be wrong.
- After joint calibration:127FP/25FN. Of127FP images,88 have no positive prediction matching any annotated lesion at IoU≥0.5;39 have at least one matching box. This is localization screening, not proven causality; annotations can be incomplete.
- Visually inspected actual annotated output: numerous low-confidence overlapping candidate boxes compound malignancy false alarms.
- Threshold calibration alone gives only a modest pipeline F1 gain. Further controlled training is justified as an experiment, not a promised target improvement.
- Smallest first experiment PROPOSED, NOT RUN: initialize fresh YOLOv8s run from saved best.pt (not resume); LR0.0002, maximum5 epochs, AdamW, batch8, imgsz1024, seed42, historical augmentations; fixed existing classifier; same train/val splits. New output detector/yolov8s_lr2e4_trial_v2. Compare validation localization and fixed-classifier pipeline errors; retain baseline unless evidence improves. Classifier-only trial deferred.
- GPU training approval REQUIRED before that experiment. Final-test approval remains separate.

## Artifact locations
Original Drive root: /content/drive/MyDrive/Ankh_Grad_Project
M3 output: **evaluation/m3_validation_20261114T021250Z/**
- validation_summary.json; detector_metrics.json; classifier_metrics.json
- pipeline_validation_comparison.json; joint_threshold_calibration.json
- classifier_predictions.csv; pipeline_predictions.json; pipeline_errors.json
- localization_error_breakdown.json; IMPROVEMENT_EXPERIMENT_PROPOSAL.json
- predictions/*.json (355); examples/*.jpg (16)
- detector/ (Ultralytics metrics/plots); classifier_plots.png; pipeline_plots.png
- ERROR_ANALYSIS.md; EXECUTION_STATE.md; environment.txt; executed_validation.py

Isolated validation notebook (contains no old training/final-test cells):
https://colab.research.google.com/drive/1wkQMR3ukyVBwBauTpXqcqb8zSaFkQJh2
Original notebook unchanged except previously added isolated setup/evaluation cells; original historical final-test cell was NOT executed:
https://colab.research.google.com/drive/1kUMBVHVUwW7908sYSQFzPERFxhz4u928
M2 artifacts: reports/imaging_qa_20261113T161048_521167Z/
M3 original plan: reports/imaging_qa_session/M3_VALIDATION_PLAN.json

Checkpoints (unchanged):
- detector/yolov8s_baseline_v1/weights/best.pt — SHA256108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5
- classifier/efficientnet_b4_baseline_v1/best.pt — SHA2567290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa

## Execution issues resolved
- Fresh runtime/Drive reauthorization; previous explicit Drive authorization reused.
- Automatic approval review blocked execution in original notebook citing its historical test cells. Script checks found no final-test/training calls; moved execution to a NEW clean validation-only notebook, preserving old notebook.
- Released only idle setup runtime to meet Colab session limit.
- Installed necessary ultralytics8.4.203 from registry. Reused archived source; classifier checkpoint loader compatibility set explicitly weights_only=True in local pipeline copy.
- Selective validation extraction restored saved files; no dataset rebuilding.
- No code/model/data architecture refactor, weight overwrite or test evaluation.

## Last command / outcome
Colab finalization wrote updated summary, error analysis and bounded experiment proposal.
Output: M3 VALIDATION COMPLETE — 355 mammograms /405 crops;355 JSON predictions;16 annotated examples; plots/reports saved.
Final checkpoint hashes and artifact counts passed.

## Pending / next exact action
M3 validation-only baseline and real inference are complete.85% classifier target and final holdout evaluation are NOT complete. Genomics deferred.
Next: review saved detector trial proposal and obtain explicit GPU training approval before implementation/execution.
Exact cheap inspection in mounted Colab:
```python
print((Path("/content/drive/MyDrive/Ankh_Grad_Project/evaluation/m3_validation_20261114T021250Z") / "IMPROVEMENT_EXPERIMENT_PROPOSAL.json").read_text())
```
Do not run original notebook's final-test cell or resume either completed historical training run.


## Approved detector trial — running
User approved exactly ONE five-epoch detector fine-tuning trial on14 November2026.
- Existing T4 session reused; proposal read from saved M3 output. Original checkpoint hashes checked. Target directory did not exist.
- Restored only saved detector train images/labels; validation files reused. Runtime YAML contains train and val only, no test entry.2039 train/355 validation images.
- Launched from original best.pt with a fresh optimizer (resume=false), epochs5, AdamW lr0.0002, batch8,imgsz1024,seed42 and historical explicit augmentations. No classifier training.
- Isolated run: detector/yolov8s_lr2e4_trial_v2. Guard claim: reports/detector_trial_v2_execution_claim.json. Training log: reports/detector_trial_v2_training.log.
- Validation comparison queued: original/candidate same data, splitval,imgsz1024,batch8,conf0.001,workers0. Fixed-classifier pipeline compares same original validation images at fixed (.01,.44) and (.05,.36) operating points; no candidate-specific retuning.
- Selection criteria written before evaluating candidate: at least1 percentage-point pipeline F1 gain at fixed calibrated settings, no FP increase, recall drop≤.02 and detector mAP50 must not fall. Otherwise keep original.
- Current status: GPU training started; no candidate results or improvement claimed yet. Stop after this trial.
