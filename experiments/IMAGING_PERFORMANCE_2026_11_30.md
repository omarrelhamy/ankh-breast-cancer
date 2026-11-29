# ANKH imaging results for the November 30 supervisor meeting

The comparison uses development data from 183 patients, with 348 distinct mammograms and 405 annotated lesion crops. The new experiment reuses saved model predictions and uses five patient-grouped folds for calibration. It produced a higher-recall crop ensemble option and no improvement to the selected pipeline. GPU training was blocked before the first epoch. All three primary F1 targets remain open.

| Evaluation | F1 before | F1 after | Precision after | Recall after | Confusion after | Decision |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| YOLO localization, 405 lesions | 0.2040 | Pending P2 | 0.1360 frozen | 0.4074 frozen | 165 TP / 1,048 FP / 240 FN frozen | Retain original |
| EfficientNet-B4, 405 crops | 0.7268 | Pending staged B4 | 0.6618 frozen | 0.8059 frozen | 165 / 70 / 33 / 137 frozen | Retain original |
| B4 + ResNet, 405 crops | 0.7578 fixed blend | 0.7533 grouped | 0.6860 | 0.8353 | 170 / 65 / 28 / 142 | Keep as a higher-recall development result |
| Full imaging, 348 mammograms | 0.6459 | 0.6427 grouped | 0.5214 | 0.8375 | 65 / 123 / 26 / 134 | Reject and retain frozen pipeline |

Confusion columns for classification use TN / FP / FN / TP. The fixed ensemble had 187 / 48 / 37 / 133, and the original full pipeline had 65 / 123 / 25 / 135. Detector statistics use confidence 0.05, a maximum of 10 proposals, and one-to-one IoU matching at 0.50. True negatives are undefined for object localization. Historical YOLO mAP50 was 0.2956 and mAP50–95 was 0.1247 on the 355-entry validation export. The capped archive excludes part of the confidence-ranked proposal stream, so comparable 348-image mAP requires fresh inference.

## Measured changes and remaining errors

- **Localization.** Frozen YOLO matched 42/197 calcifications (21.3%) and 123/208 masses (59.1%), with 3.01 false proposals per mammogram. The prepared P2 runner combines a stride-4 head and native patch training. Its added head starts with fresh parameters and the original compatible paths transfer. It excludes the known incomplete training image and mines off-annotation candidates away from labeled boxes. Their status as clean negatives beyond available annotations remains unverified. P2 precision, recall, mAP and size-stratified gains remain unmeasured.
- **Crop classification.** Constrained calibration recovered nine net malignant crops versus the fixed blend, with 17 extra benign false positives. Against original B4 it found five more malignant crops and generated five fewer false positives. Calcification crop F1 rose from 0.6821 to 0.7283 and mass crop F1 from 0.7647 to 0.7745 versus B4. The comparison reflects a B4/ResNet decision policy. A trained B4-only candidate requires the staged backbone run using all 2,375 training crops. The grouped blend scores are out-of-fold estimates and do not define a single deployment threshold.
- **Complete pipeline.** The proposal-level blend or consensus policy could not improve the frozen operating point. Four folds fell back to the original. One held-out malignant mammogram scored 0.3643 under both policies, and the trial threshold of 0.3747 changed it from a true positive to a false negative at identical false-positive count. All three saved YOLO proposals were away from the malignant annotation in this example. The corrective additive ResNet rule preserved all original calls but found zero calibration rescues at a budget of zero added benign false positives in all five folds. The previous global/local experiment reached 0.6667 with malignant recall falling from 84.4% to 78.1%. A refreshed global model, full-image low-confidence localization and the trained detector/classifier ablations are pending. No new hidden holdout data entered this comparison.

## Reproduction and checkpoints

```bash
python -m vision.recall_constrained_calibration \
  --manifest manifest.csv --corrected validation_manifest_v2.csv \
  --paired-crops paired_predictions.csv --b4-cache pipeline_predictions.json \
  --resnet-cache candidate_pipeline_predictions.json --out calibration.json
```

The output records the input SHA-256 digests, each fold's selected configuration, confusion matrices, AUC, average precision and numerical examples. Corrected manifest and archived crop prediction hashes are checked before evaluation. Inputs came from the [frozen manifest](https://drive.google.com/file/d/1JfOX8atIgInKbiMp5jbiXMctacvGnvy2/view), [corrected manifest](https://drive.google.com/file/d/1TEyKK9lOwuuuZ0gcvOAXTLV1Yv2ZeQvI/view), [paired crop predictions](https://drive.google.com/file/d/1Cpk66FkPOaEgQboqxnuv66OrQvwGA-HD/view), [B4 proposals](https://drive.google.com/file/d/1gf7Q9WFm9e5Cfm067jo8fG0p1-lwRe0I/view) and [ResNet proposals](https://drive.google.com/file/d/1-j1Geow0StNpUDx1YZY192NFMzxWeFE6/view).

Two full local replays produced byte-identical aggregate JSON and source compilation passed. Local CUDA was unavailable and the existing Colab notebook opened to a signed-out Google account chooser. The historical Google Drive archive confirms the project has scoped crop inputs, while the native training JPEG tree used by the original CBIS-DDSM workflow was unavailable in the local runtime. No new weights exist. Keep the [original checkpoint export](https://drive.google.com/file/d/16Jk18_sOU9Xi5P6-xmqO92J3JUHh11gf/view) and the exact configuration and training entry points from the [architecture record](IMAGING_ARCHITECTURE_2026_11_29.md). The GPU runs require the authorized Colab session, the scoped crop package, the native development ZIP, and for P2 the original train-only JPEG series. No upload of patient-linked inputs to Colab was attempted in this session.

[Machine-readable results](results/recall_constrained_calibration_2026_11_29.json)
