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

## Controlled detector trial — completed, original retained
User explicitly approved exactly ONE five-epoch detector fine-tuning experiment.
GPU: Tesla T4. Training call including its final validation: **440.1 seconds**. Five result rows verified. Best validation mAP50-95 checkpoint: **trial epoch4**; fifth-epoch last checkpoint also preserved.
Initialization: original best YOLOv8s checkpoint, fresh AdamW optimizer, resume=false. LR0.0002,batch8,imgsz1024,seed42,patience0. Explicit historical augmentations preserved. Full actual settings in args.yaml (including Ultralytics defaults: warmup_epochs3,warmup_bias_lr0.1,lrf0.01; mosaic closed at start for this short trial).
Runtime YAML contained train and val only.2039 training images/355 validation images. Only saved training detector members restored; no rebuilding, QA rerun, classifier training or final-test image/crop access.

### Matched detector validation
Both original and candidate freshly evaluated with identical data,splitval,imgsz1024,batch8,conf0.001,workers0,Ultralytics8.4.203.
| Metric | Original | Candidate |
|---|---:|---:|
| Precision |0.4332122556|0.4680715932|
| Recall |0.2987654321|0.2765432099|
| mAP50 |0.2956451956|0.2945754465|
| mAP50-95 |0.1246589745|0.1199739661|

### Unchanged-classifier pipeline
Same355 original validation mammograms. Original baseline predictions reused at identical inference settings; candidate predictions freshly generated. Classifier checkpoint and weights unchanged; no candidate-specific threshold selection.
| Fixed operating point | Metric | Original | Candidate |
|---|---|---:|---:|
| Detector0.01/classifier0.44 | F1 |0.6289308176|0.6169772257|
| Same | Precision |0.4777070064|0.4656250000|
| Same | Recall |0.9202453988|0.9141104294|
| Same | FP / FN |164 /13|171 /14|
| Detector0.05/classifier0.36 | F1 |0.6448598131|0.6000000000|
| Same | Precision |0.5207547170|0.4902723735|
| Same | Recall |0.8466257669|0.7730061350|
| Same | AUC |0.7085410276|0.6720187883|
| Same | TN / FP / FN / TP |65 /127 /25 /138|61 /131 /37 /126|

Selection criteria saved before candidate evaluation: fixed-calibrated pipeline F1 gain≥0.01, no FP increase, recall drop≤0.02 and detector mAP50 must not fall. Candidate failed. Pipeline performance regressed at both unchanged operating points despite higher detector precision. **Selected model: ORIGINAL BASELINE.**
This is one validation experiment, not statistical/clinical validation. Classifier F10.72679 and85% target status are unchanged.

### Trial artifacts and checkpoint hashes
Drive run: **/content/drive/MyDrive/Ankh_Grad_Project/detector/yolov8s_lr2e4_trial_v2/**
- args.yaml,results.csv,results.png,training/validation plots,weights/best.pt,weights/last.pt.
- comparison/comparison.json,baseline_vs_candidate.csv,baseline_vs_candidate.png,TRIAL_REPORT.md,EXECUTION_STATE.md,selected_model.json.
- comparison/baseline/ and comparison/candidate/: matched Ultralytics validation metrics/plots.
- comparison/candidate_predictions/*.json (355); candidate_predictions.json; examples/candidate_01.jpg through08.jpg.
- comparison/training.log and execution_claim.json.
- Original training log: reports/detector_trial_v2_training.log; single-execution guard: reports/detector_trial_v2_execution_claim.json.
- Training/comparison code and outputs preserved in existing Colab notebook: https://colab.research.google.com/drive/1wkQMR3ukyVBwBauTpXqcqb8zSaFkQJh2

SHA256:
- Original detector unchanged:108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5
- Original classifier unchanged:7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa
- Candidate best:a171b836606c6d9dc265d138b37a37e53cb4734bc2fb265f9cdb0dff4ee1b95a
- Candidate last:5ba43e136838c7418f98cb4a554b5503736f827e1be48393599b81a0e6e3aa70

Original checkpoint hashes reverified after all execution; no original checkpoint overwritten. Candidate kept only as experiment evidence, not promoted.

## Last command / outcome
Finalization saved comparison CSV/plot/report, selection record and hashes; verified exactly5 epochs and355 candidate inference records.
Output: TRIAL_COMPLETE; BEST_TRIAL_EPOCH4; SELECTED original_baseline; original hashes unchanged; no further training authorized.
Fixed the report's initial duration field:440.1seconds is measured training call;653.65seconds is training plus matched comparison/inference.

## Pending / next exact action
**STOP: single-trial authorization exhausted.** No more training or final-test evaluation is authorized.
Keep original YOLOv8s + original EfficientNet-B4 baseline. Review saved failure/localization evidence before proposing any separate intervention; do not automatically increase epochs.
Exact cheap inspection:
```python
print((Path("/content/drive/MyDrive/Ankh_Grad_Project/detector/yolov8s_lr2e4_trial_v2/comparison") / "TRIAL_REPORT.md").read_text())
```
Genomics and final holdout remain deferred. No performance improvement fabricated.


## Comparative classifier stage — preflight complete (2026-11-14)
New user authorization permits exactly ONE pretrained ResNet-50 training run, maximum20epochs with early stopping, only on free GPU; supersedes earlier no-further-training status for this classifier comparison only. No extra YOLO training or holdout access authorized.
Executed in existing clean Colab with free Tesla T4. Saved2375train/405val crops restored selectively without rebuilding. Train/val patient isolation passed; original detector and EfficientNet checkpoint hashes unchanged. Pretrained ResNet-50 ImageNet1K_V1 forward/backward smoke passed; peak GPU2,186.35MiB; median batch16 backward step0.1812s; estimated max20epochs13.5minutes (estimate, not measured training).
Baseline saved-prediction lesion analysis: calc197,F1.682081,AUC.798427,FP36/FN19;mass208,F1.764706,AUC.868253,FP34/FN14. At detector confidence.05, saved top10 proposal localization matched42/197calc and123/208mass, with1084unmatchedboxes/355images; these are proposal screening counts, not AP statistics or verified healthy-tissue false alarms.
Drive isolated directory: classifier/resnet50_comparison_v1/. Saved error_analysis.json,baseline_errors_by_lesion.csv,experiment_config.json,smoke_compute_estimate.json,EXECUTION_STATE.md. Existing transforms380px/padding/normalization/loss/optimizer reused; historical B4 budget30/patience8 versus new bounded20/patience5 is disclosed. Literature/methods and one-run guard prepared.
Last command: Colab cell11 invoked guarded comparison_trainer.main(), epochs20,patience5,batch16,lr1e-4,freeze2,seed42. Training launch requested; completion not yet verified.
Next exact command: inspect cell11 training output; once complete, execute identical405-crop comparison and original-YOLO inference. Do not start a second run.


## Comparative training stage — complete
Exactly ONE ResNet-50 comparison run completed on freeTeslaT4. Early stopping ended at18epochs (cap20,patience5); best training-selected checkpoint was epoch13. Measured training+validation/checkpoint walltime958.6seconds (15.98minutes). Original checkpoints preserved; candidate best.pt and resumable last.pt isolated under classifier/resnet50_comparison_v1/. No second training run authorized.
Last command: guarded comparison_trainer.main(); output early stopping; Validation complete; RESNET_TRAINING_COMPLETE958.6 18.
Next exact command: execute queued cell12 validation-only matched classifier/pipeline comparison; do not rerun training.
