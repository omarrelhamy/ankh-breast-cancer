# ANKH November 29 continuation

Resumed the saved YOLOv8s epoch-one run with optimizer, scaler and EMA state. The update counter advanced from 20 to 40, and all 33 changed EMA parameter tensors were in the detection head. Completed one additional 1024-resolution head-only epoch on the original 40 training patients, including 24 from the smaller half of calcification patients. Restored the saved epoch-one EMA weights through the standard Ultralytics resume path. The earlier 80-image run exited during validation and produced no checkpoint.

## Paired native detection and pipeline, 48 mammograms

| Metric | Frozen baseline | Recovered epoch 1 | Resumed epoch 2 |
|---|---:|---:|---:|
| Detector f1 | 0.2211 | 0.1843 | 0.1732 |
| Detector map50 | 0.1906 | 0.1717 | 0.1670 |
| Detector map50_95 | 0.0728 | 0.0662 | 0.0656 |
| Detector precision | 0.1538 | 0.1242 | 0.1143 |
| Detector recall | 0.3929 | 0.3571 | 0.3571 |
| Detector TP/FP/FN | 22/121/34 | 20/141/36 | 20/155/36 |
| Calcification hits | 6/32 | 6/32 | 6/32 |
| Mass hits | 16/24 | 14/24 | 14/24 |
| Pipeline F1 | 0.6667 | 0.6774 | 0.6885 |
| Pipeline AUC | 0.7231 | 0.7344 | 0.7326 |
| Pipeline TN/FP/FN/TP | 8/16/4/20 | 7/17/3/21 | 8/16/3/21 |

All 48 original JPEGs passed the saved SHA-256 and dimension checks. Fixed detector operating point confidence 0.05, top 10 and IoU 0.50. AP is the single-lesion-class 101-point interpolated precision average at confidence-ranked proposals, floor 0.001 and at most 100 predictions per mammogram. AP50–95 averages ten IoUs. These AP numbers describe this paired sample. The previous 0.2932 detector F1 was a different proposal-filter experiment that retained only four matched calcifications.

Complete pipeline uses frozen B4, 10% crop padding, maximum crop score and threshold 0.36. Green boxes show annotations and orange boxes show predictions with B4 probabilities. Prior full-cohort F1 is 0.6459 on 348 images. The new paired comparison uses the 48-image cohort.

## Classifier, 405 archived development annotation crops

| Metric | Frozen B4 | Adapted B4 | Existing B4/ResNet ensemble |
|---|---:|---:|---:|
| f1 | 0.7268 | 0.7282 | 0.7578 |
| accuracy | 0.7457 | 0.7457 | 0.7901 |
| recall | 0.8059 | 0.8118 | 0.7824 |
| specificity | 0.7021 | 0.6979 | 0.7957 |
| auc | 0.8350 | 0.8345 | 0.8673 |
| TN/FP/FN/TP | 165/70/33/137 | 164/71/32/138 | 187/48/37/133 |

The B4 adaptation trained the existing linear head for three epochs, using 96 training proposals matched at IoU ≥0.50. The four mass/calcification and benign/malignant groups each contributed 24 enhanced crops. The feature extractor stayed frozen and the head received a penalty for drifting from its original weights. B4 threshold remained 0.44. The equal-weight ensemble replay used aligned archived probabilities at 0.48. On identical native 48-image proposals from the original YOLO checkpoint, replacing only the classifier head changed pipeline F1 from 0.6667 to 0.6667.

The training and evaluation ran on CPU and excluded the hidden holdout. The native candidate comparison is limited to the 48 recovered originals. I retained the original YOLO and B4 configuration. Epoch two added 34 detector false positives and matched the same six calcifications, with one net additional malignant mammogram classified correctly at the pipeline threshold. That pilot gain does not justify replacing the detector. The B4 adaptation produced no pipeline F1 gain. The original equal-weight ensemble remains the strongest archived crop comparator.

Resumed detector checkpoint SHA-256: a9505edd6c06d8c5a363d29b7880ac9d2e2ba91947694fa0870087f87e3fb0c1
B4 head checkpoint SHA-256: 9269d6b466bd50edc96db89f387652b21ed92c67f828fbb40f3b53b934a6f999

The scripts in PR #21 reproduce the continuation, localized head fit and evaluation. Use the baseline B4 checkpoint with the localized head checkpoint to restore the experimental head.
