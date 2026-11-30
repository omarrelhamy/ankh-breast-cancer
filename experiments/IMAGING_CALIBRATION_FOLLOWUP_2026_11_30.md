# ANKH imaging follow-up | November 30

The frozen YOLOv8s and EfficientNet-B4 remain selected. The fresh calibration used archived predictions from 183 patients, covering 348 distinct development mammograms and 405 development crops. No hidden holdout images or predictions entered the evaluation. P2 and staged B4 training have yet to start. The local workspace had no CUDA device, and Google passkey authentication failed before the existing Colab notebook could connect. The original training notebook identifies the native train source as `awsaf49/cbis-ddsm-breast-cancer-image-dataset`. The verified Drive native archive covers development images. The exact train-only series and an authorized GPU are still required for P2.

## Supervisor results

| Endpoint | Frozen or prior F1 | Evaluated F1 | Precision | Recall | Confusion | F1 target |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| YOLO localization | 0.2040 | 0.2040, grouped calibration | 13.60% | 40.74% | 165 TP / 1,048 FP / 240 FN | ≥0.75 |
| EfficientNet-B4, standalone crops | 0.7268 | 0.7268, grouped cutoff | 66.18% | 80.59% | 165 / 70 / 33 / 137 | ≥0.80 |
| B4 + ResNet, crops | 0.7578 fixed blend | 0.7533, prior grouped blend | 68.60% | 83.53% | 170 / 65 / 28 / 142 | — |
| Full pipeline, mammograms | 0.6459 | 0.6476, low-confidence rescue trial | 52.31% | 85.00% | 64 / 124 / 24 / 136 | ≥0.75 |

Classification confusion is TN / FP / FN / TP. The fixed blend had 187 / 48 / 37 / 133, with 73.48% precision and 78.24% recall. The frozen pipeline had 65 / 123 / 25 / 135, with 52.33% precision and 84.38% recall. The prior proposal-level blend yielded pipeline F1 0.6427. Prior global/local fusion yielded 0.6667 with recall 78.13% and 10 fewer malignant true positives. The earlier exploratory global additive rule reached 0.6492 by recovering one malignant case at the same benign false-positive count. These are development results. The selected pipeline stays at 0.6459. [Prior grouped results](IMAGING_PERFORMANCE_2026_11_30.md) · [Global/local experiments](IMAGING_ARCHITECTURE_2026_11_29.md)

## Localization and pipeline decisions

- **Confidence and additional suppression.** Five patient-grouped folds tested confidence cutoffs from 0.01 to 0.30 and additional suppression at IoU cutoffs from 0.20 to 0.60. Each fit fold had to retain at least the original number of matched lesions of both types and preserve every original malignant true-positive case. Confidence-only, suppression-only and joint calibration all selected the frozen cutoff of 0.05 with no extra suppression in every fold. YOLO matched 42/197 calcifications and 123/208 masses. It produced 3.01 false-positive boxes per mammogram. Historical mAP50/50–95 was 0.2956/0.1247 on 355 validation entries. The archived stream was already suppressed and capped at 10 boxes per image, so changing the original inference NMS and measuring comparable mAP require fresh inference on the 348 mammograms.
- **Why the larger YOLO F1 was rejected.** At a fixed 0.10 cutoff, localization F1 was 0.2757 and detector FP fell from 1,048 to 383. Calcification matches fell from 42 to 15, mass matches fell from 123 to 111, and malignant case TP fell from 135 to 100. At 0.01, localization found 24 more calcifications and 17 more masses, with 1,808 extra false-positive boxes. The baseline architecture audit found that 70 of 197 calcification boxes had a short side below 32 pixels at the model input. Training and inference with the P2 candidate remain necessary to measure any spatial-resolution benefit. [Prior size analysis](IMAGING_ARCHITECTURE_2026_11_29.md)
- **Additive low-confidence rescue.** A B4 score on a sub-0.05 archived proposal could promote a frozen benign case. Each fit fold selected a threshold with zero newly positive benign cases. Held-out predictions recovered one malignant case, added one benign false positive and preserved all 135 original malignant calls. The added boxes had IoU 0.030 and 0.000 with the reference lesions. The recovered malignant case therefore remains a localization miss. That trade-off did not justify promoting the candidate. [Actual mammogram comparisons](https://chatgpt.com/library?file_id=libfile_859818f3cd5081919a6ed90dc02e87e8&account_id=personal)
- **B4 calibration.** The standalone B4 cutoff remained 0.44 in all five folds when fit-fold malignant recall had to be preserved overall and separately for masses and calcifications, with no added benign false positives on the fit fold. Calcification crop F1 remained 0.6821 and mass crop F1 0.7647. The saved higher-recall ensemble is an independent research candidate. Staged B4 weights and the ablations with newly trained models are pending.

## Reproduce the development replay

```bash
python -m vision.detector_cache_calibration \
  --manifest manifest.csv --corrected validation_manifest_v2.csv \
  --cache pipeline_predictions.json --out detector_cache_report.json
```

The detector replay uses no GPU and two executions produced byte-identical JSON. The standalone B4 replay uses `read_crop_predictions` and `compare` from `vision.recall_constrained_calibration` on `paired_predictions.csv`, with `frame.b4` as both the reference and sole candidate score, cutoff 0.44, groups `frame.patient_id` and masks for `calc` and `mass` from `frame.lesion_type`. [Inputs and checkpoint links](IMAGING_PERFORMANCE_2026_11_30.md) · [Detector results and fold settings](results/detector_cache_calibration_2026_11_30.json) · [Standalone B4 results](results/b4_only_calibration_2026_11_30.json)

The original YOLOv8s and B4 checkpoint SHA-256 digests and GPU entry points are recorded in the architecture report. P2 requires the source train JPEGs and review of the mined hard negatives against available source annotations. B4 requires the scoped archive with 2,375 training crops. The new-detector, new-classifier and combined ablations, fresh corrected-cohort detector mAP and trained-model prediction overlays are outstanding. [Checkpoint identities and staged configs](IMAGING_ARCHITECTURE_2026_11_29.md)
