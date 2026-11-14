# ANKH — latest verified execution state (14 November 2026)

## Branch and provenance
- Branch: `verify/imaging-baseline-2026-11-13`; main unchanged; PR9 remains unmerged.
- Resumed from `0e8cc0f832ea12dbfeddf2b21704e28f9c36839d`.
- Latest source/research commit before this state update: `a06f36728c16b0e6c0a52a154d773eb48c0f2d07`; training completion record: `262d30d0a45ec03367233af3a18259fa8477c466`.
- The enclosing GitHub commit identifies this final state update. Historical M2/M3 baseline and detector-trial evidence remains in the starting commit.
- Vision: multimodal breast-cancer clinical decision-support research prototype. Future genomic variant interpretation is independent evidence; genetic risk is not proof of current cancer. No clinical-validation claim.

## Completed and verified
1. Reused saved manifest, prepared data, checkpoints and predictions; no M1/M2 reaudit or rebuilding. Earlier M2 engineering QA and failed five-epoch detector trial remain complete; original YOLO retained.
2. Saved baseline classifier errors by lesion type and threshold; screened localization of saved top10 YOLO proposals. At confidence.05:42/197 calcification lesions and123/208 mass lesions matched at IoU≥.5;1084 unmatched proposals. These are proposal-screening counts, not AP statistics or verified healthy-tissue false positives.
3. Saved cited comparison of four peer-reviewed CBIS-DDSM studies: Liao2024,Shen2019,Agarwal2019,Petrini2022; justified ResNet50 comparator and retained EfficientNet/YOLO baseline rationale. See docs/M3_COMPARATIVE_RESEARCH.md and Drive report.
4. Selectively restored2375 training and405 validation classifier crops from existing ZIP. Train/val patient isolation, class order and crop/truth alignment passed. No holdout image/crop reads or evaluation.
5. Free TeslaT4 pretrained ResNet50 ImageNet1K_V1 forward/backward smoke passed. Batch16 median full backward step.1812s; peak2186MiB; initial20epoch estimate13.5minutes was an estimate, not the actual runtime.
6. Exactly ONE authorized ResNet50 run: max20epochs, patience5, stopped after18; bestepoch13; measured training+validation/checkpoint walltime958.592751seconds (15.98minutes). One-run guard saved before training. No automatic second trial.
7. Reused existing trainer/transforms:380px padded crops,ImageNet normalization,existing augmentation,batch16,AdamW LR1e-4/weightdecay1e-4,focal gamma2/alpha1400÷2375,freeze2epochs,seed42,dropout.4,cosine schedule20. Historical B4 budget30/patience8 differs; this is not a pure architecture-only causal study. Both archived/current trainers freeze backbone batchnorm in eval mode.
8. Fresh B4 predictions on identical405 crops reproduced saved probabilities within1e-5. Evaluated both classifiers at.5 and the same validation F1 threshold grid.05–.95 step.01.
9. Reclassified355 actual original validation mammograms using cached ORIGINAL YOLO detections and identically regenerated enhanced crops for BOTH classifiers. No detector changes/retraining. Saved355 candidate schema1.0 JSON,8 annotated examples,paired control predictions,metrics/plots/error records/source/environment.
10. Original detector/classifier hashes reverified unchanged after execution. Candidate best/last preserved separately.
11. Technical report, student explanation, methods,ROC/PR/confusion/training/subtype/pipeline charts,500-resample patient-cluster bootstrap and selection record saved to Drive.

## Crop validation — malignant-positive binary F1, n405
| Model | Threshold | F1 | Precision | Recall | AUC | Accuracy | TN/FP/FN/TP |
|---|---:|---:|---:|---:|---:|---:|---|
| EfficientNetB4 |.44|.726790451|.661835749|.805882353|.835018773|.745679012|165/70/33/137|
| ResNet50 |.48|.754716981|.696517413|.823529412|.857296621|.775308642|174/61/30/140|

At fixed.5: B4F1.675078864; ResNetF1.750716332.
Current.80classifierF1target unmet by.045283019. Earlier.85target also remains unmet.
Subtype F1: B4 calc.682081/mass.764706; ResNet calc.754491/mass.754902.
Paired bootstrap:183validation patient clusters,500resamples,cropF1 difference95%percentile interval[-.019160856,.068236161]; includeszero and does not remove model/threshold-selection bias.
Epochs/thresholds use the SAME validation data: optimistic selection results, not unbiased holdout or clinical evidence.

## Original-detector pipeline comparison — n355
Primary matched protocol: detector confidence.05; freeze each classifier's crop-selected threshold before pipeline scoring.
| Model | Classifier threshold | F1 | Precision | Recall | AUC | Accuracy | TN/FP/FN/TP |
|---|---:|---:|---:|---:|---:|---:|---|
| B4 matched cached-box control |.44|.630208333|.547511312|.742331288|.705713190|.600000000|92/100/42/121|
| ResNet candidate |.48|.631299735|.556074766|.730061350|.692292945|.608450704|97/95/44/119|

Pipeline F1 gain only.001091401; FP fell5 but FN increased2 and AUC fell.01342. Failed documented ≥.01 pipeline-F1 promotion rule.
At legacy detector.05/classifier.36: matched B4F1.641686183 vs ResNet.633802817.
Exploratory SAME-validation joint tuning: matched B4F1.643026005(det.05/cls.37,FP124/FN27); ResNet.656842105(det.01/cls.49,FP156/FN7). Increased false alarms and optimistic retuning do not establish a meaningful model improvement.
**SELECTED: original YOLOv8s + original EfficientNetB4. Candidate archived, not promoted.**

Historical original unrounded-pipeline calibratedF1 **.644859813** remains unchanged as a separate result. Historical det.05/cls.44 F1.625 differs from newly recropped control. Saved YOLO boxes were rounded.1px; both current models used identical regenerated crops. This is a fair cached-proposal comparison, not bitwise historical full-pipeline reproduction; do not replace historical metrics with it.
Ultralytics reported detector P/R refer to the maximum smoothed-F1 confidence; conf.001 is the AP proposal floor. Detector mAP50 remains historical verified.295645196; no new detector evaluation/training.
Most primary matched FP images lacked positive boxes matching annotations:74/100B4,66/95ResNet. This is localization screening, not causal proof; annotations may be incomplete. No detection is not evidence of no cancer.

## Compute
Matched FP32 T4 forward benchmark,batch16,5warmup+20timed batches,excludes transfer/preprocessing:
- B4:17,550,409parameters;70,957,499checkpointbytes;147.645ms/batch (9.228ms/crop);405crop loader+evaluation wall5.613s.
- ResNet:23,510,081parameters;94,361,943checkpointbytes;129.480ms/batch (8.093ms/crop);405crop loader+evaluation wall7.939s.
These are measured inference protocols, not a historical training-speedup claim; B4 training time was not remeasured.

## Paths and artifacts
Drive root: `/content/drive/MyDrive/Ankh_Grad_Project`.
Original prepared archive: `prepared_data_clean_v1.zip`; do not retry connector download (HTTP413); use mounted Drive.
Original audited source: `vision_pipeline_restart.zip`.
Original checkpoints:
- `detector/yolov8s_baseline_v1/weights/best.pt`
- `classifier/efficientnet_b4_baseline_v1/best.pt`
New isolated run/report directory: **classifier/resnet50_comparison_v1/**.
Folder: https://drive.google.com/drive/folders/1fJlBr7yCW6xC4yNnZDVxzYHy5lqO104p
Report: https://drive.google.com/file/d/1ttwC0musI1yBX7ba9bTqFB8Ar_NjO_J_/view?usp=drivesdk
Examples: https://drive.google.com/drive/folders/1SEYb5znJJ5DPqppI25IpxvkfduUWHYfB
- best.pt,last.pt,training.log,metrics.json,settings.json,experiment_config.json,execution_claim.json,training_execution.json.
- M3_COMPARATIVE_TECHNICAL_REPORT.md,STUDENT_SUMMARY.md,RESEARCH_AND_METHODS.md,EXECUTION_STATE.md.
- crop_comparison.json,model_comparison.csv,classifier_metrics_by_lesion.json,threshold_sweeps.json,inference_cost.json.
- pipeline_comparison.json,paired_pipeline_errors.json,historical_vs_cached_control.json,paired_patient_bootstrap.json,selected_model.json,checkpoint_hashes.json.
- candidate_pipeline_predictions/*.json(355),candidate_pipeline_predictions.json,baseline_cached_pipeline_predictions.json,examples/*.jpg(8).
- classifier_comparison.png,training_curves.png,pipeline_and_lesion_comparison.png.
- preflight/train/evaluate/finalize/closeout_executed.py,archived_classifier_training_source.py,environment.json,evaluation_protocol_notes.json.
Historical baseline artifacts: evaluation/m3_validation_20261114T021250Z/.
Notebook: https://colab.research.google.com/drive/1wkQMR3ukyVBwBauTpXqcqb8zSaFkQJh2
Original notebook/paths preserved; no RunAll.

SHA256:
- Original detector:108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5
- Original classifier:7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa
- ResNet best:43c0be1f74435f1d0db016b65db102d491e7500feaf7156cfae67caa56fa1fc7
- ResNet last:87c28f88f659c4cce1beaebecadfbdfed023c4333f375762519a5950f6d5049f

## Last command and outcome
Colab cell14 closed reports, exported paired errors and historical-control differences, verified355JSON/8examples and original hashes; displayed actual comparison plot, visually reviewed.
Output: FINAL_VERIFIED18epochs;best13;SELECTED ORIGINAL BASELINE.

## Pending and next exact command
**STOP training: single classifier-trial authorization exhausted.** No paid GPU, dataset rebuild, further YOLO/classifier training or holdout access occurred.
Review calcification misses/unmatched proposals before proposing a separately approved intervention; do not chase.80 by automatic reruns.
Genomics, external clinical validation and final holdout remain deferred; risk variants are not a diagnosis.
```python
from pathlib import Path
print((Path("/content/drive/MyDrive/Ankh_Grad_Project/classifier/resnet50_comparison_v1") / "M3_COMPARATIVE_TECHNICAL_REPORT.md").read_text())
```


## Final technical closure — pre-holdout freeze (14 November 2026)
- Explicit user authorization: one frozen independent holdout evaluation; no training, threshold tuning, extra experiments, merge or cleanup.
- Verified clean manifest SHA256 c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925; patient/image split isolation passed. Training summary links both original checkpoint hashes to that manifest; classifier settings and detector args use data_clean_v1.
- Reproduced saved historical validation pipeline F1 0.6448598130841121 without rerunning model inference.
- Frozen configuration SHA256: cc07701c7fdaa9e4b48646f26247c8ca5800e9d472f83f2585b90808988bcd01.
- Frozen standalone crop threshold .44; historical full pipeline proposal floor .01, top10 proposals, reported rounded confidence >=.05, pipeline malignant threshold .36. Original unrounded crop geometry; archived CLAHE/padding/380px/ImageNet preprocessing.
- Fixed detector P/R at confidence .05 and IoU .5 will be reported separately from native AP and optimized P/R diagnostics.
- Drive: evaluation/m3_final_technical_closure_v1/ contains frozen_config.json, PRE_HOLDOUT_SIGNOFF.json, training_provenance.json and isolated source.
- No critical evaluation/leakage blocker found in reviewed evidence. Calcification misses and unmatched proposals remain documented model limitations.
- Isolated evaluator initially failed importing notebook-local dependencies before any holdout access; startup log preserved, import path corrected without installing dependencies. Completion not yet claimed.
- Next: observe the guarded single evaluation; do not launch a second holdout trial or tune on results.
