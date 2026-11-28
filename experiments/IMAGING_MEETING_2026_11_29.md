# ANKH imaging evidence for November 29

The frozen YOLOv8s 1024 and EfficientNet-B4 pipeline remains the selected system. A zero-margin crop recovered two malignant cases on a 48-mammogram pilot. The full development suite has yet to establish that gain. The 0.80 crop, 0.75 detection and 0.75 pipeline F1 targets remain unmet.

| Endpoint | Baseline | Candidate | Decision |
|---|---:|---:|---|
| Detector F1, 405 lesions | 0.2040 | 0.2932 with grouped proposal filter | Reject. Calcification localization fell from 42 to 4 matches. |
| Detector precision / recall | 0.1360 / 0.4074 | 0.4406 / 0.2198 | Retain original. |
| Detector mAP@0.5 | 0.2956 historical | Unmeasured for filter | Historical AP uses original 355-UID validation. |
| B4 F1, 405 annotated crops | 0.7268 | 0.7185 with grouped threshold tuning | Retain original B4. |
| ResNet-50 F1, same crops | 0.7547 | 0.7485 with calibrated B4/ResNet blend | Retain ResNet as the strongest validated standalone crop reference. |
| Pipeline F1 / AUC, 348 mammograms | 0.6459 / 0.7115 | Calibrated blend 0.6333 / 0.7123 | Reject. Grouped F1 delta 95% interval −0.0508 to +0.0237. |
| Pipeline F1 / AUC, same 48 pilot images | 0.6667 / 0.7109 | Zero margin 0.7097 / 0.7335 | Candidate for confirmation on the full development cohort. |

B4 accuracy 0.7457, recall 0.8059, specificity 0.7021 and AUC 0.8350 at threshold 0.44. Confusion matrix (TN/FP/FN/TP) 165/70/33/137. Pipeline confusion 65/123/25/135 at threshold 0.36. Detector TP/FP/FN 165/1,048/240 at confidence 0.05 and IoU 0.50 using confidence-ordered one-to-one matching. The historical mAP comes from the original detector evaluation. The filter uses fixed original matching assignments and a 0.20 probability cutoff, with no rematching or AP estimate.

## Ranked failure analysis

1. **Unmatched proposals dominate image false alarms.** The maximum-scoring proposal was unmatched in 106 of 123 false-positive mammograms. It matched a benign annotation in the other 17. This is attribution within the available annotations.
2. **Localization dominates malignant misses.** Fourteen of 25 false-negative mammograms had no retained proposal. Ten had proposals but no match to a malignant annotation. One had a malignant match that scored below threshold. Among 197 calcifications, 42 matched, 26 had no proposal, 90 had best IoU below 0.10 despite proposals, and 39 had best IoU from 0.10 to below 0.50. For 208 masses those counts were 123, 21, 46 and 18. The full matched detection subset has conditional B4 F1 0.7643 on 165 lesions. Detection misses are excluded from that score.
3. **Aggregation and crop context matter after localization.** At a fixed threshold, grouped logistic aggregation reduced false positives from 123 to 51, but increased false negatives from 25 to 69. F1 fell to 0.6026. Full-cohort B4 crop F1 was 0.7647 for mass and 0.6821 for calcification. ResNet was 0.7549 and 0.7545 respectively.

## Paired crop and preprocessing checks

Selected 48 corrected development mammograms, one per patient, with 12 per mass/calcification and benign/malignant stratum using seed 2911. All JPEG hashes matched recorded fingerprints. Reused 143 retained YOLO proposals and freshly rescored all of them at 0%, 10% and 25% margins with the unchanged B4 checkpoint. On 22 lesions with IoU ≥0.50 matches (16 mass, 6 calcification), B4 at 0.44 scored F1 0.8182 from annotation crops and 0.8333 from 10% YOLO crops. Zero margin tied at 0.8333 and raised AUC from 0.8843 to 0.9256. At 25%, paired crop F1 fell to 0.8182. The 48-image pipeline comparison includes every sampled case, including abstentions. Confusion was 8/16/4/20 at 10% and 8/16/2/22 at zero margin. At 25%, F1 was 0.6667. Candidate selection uses the same pilot, limiting the evidence for promotion.

All 405 annotation boxes passed native image bounds checks. Fingerprinted originals matched manifest dimensions. Reused source-coordinate padding, CLAHE, square padding and B4 resize, and checked a fresh YOLO inference for in-bounds output. Ground-truth crops in the pilot were reconstructed from original pixels. The 10% replay differed from archived proposal scores by 0.00109 mean absolute error on the 22 matched lesions. No verified preprocessing defect warranted correction. Source ROI masks were unavailable in this run, so pixel-mask alignment and segmentation training remain open.

## Reproduce and run

Use the archived B4 and ResNet prediction CSV and original-image proposal JSON files with the frozen and corrected manifests. Calibration uses five patient-grouped folds, seed 42. All manual threshold choices are explicit in code. The hidden holdout was excluded.

```bash
python -m vision.meeting_replay --cache B4_pipeline.json --resnet-cache ResNet_pipeline.json --original manifest.csv --corrected corrected.csv --ensemble paired_predictions.csv --detector detector_metrics.json --out replay
python -m vision.frozen_inference --image mammogram.jpg --detector yolo.pt --classifier b4.pt --out prediction
```

For the paired pilot, add `--raw pilot_jpegs --fingerprints fingerprints.json --checkpoint b4.pt` to the first command. Inference emits the existing schema 1.0 JSON and an annotated image. Verified original YOLO and B4 hashes match the freeze. The ResNet checkpoint hash is from the archived training record.

- YOLO checkpoint `detector/yolov8s_baseline_v1/weights/best.pt`. [Download](https://drive.google.com/file/d/1er7jkR90NgNCNb4Iwg5E6JnPQRiJJZVs/view)
- B4 checkpoint `classifier/efficientnet_b4_baseline_v1/best.pt`. [Download](https://drive.google.com/file/d/1qBZO6rjuqfDOYh_r6zF47qlXQ1P6NP4S/view)
- ResNet crop reference `classifier/resnet50_comparison_v1/best.pt`. [Download](https://drive.google.com/file/d/1Cul1jzUdd0fcTPTNNXJITEdCTRWGY8iJ/view)

The two versions of the project specification PDF were byte-identical. It specifies detection, segmentation and classification without defining an original/enhanced fusion method. This run had validation originals and archived model outputs, but lacked verified paired training originals and ROI masks. No original/enhanced feature-fusion training, backbone or detector fine-tuning, or alternative-detector run completed. The workspace exposes CPU only. An earlier automatic review rejected uploading the patient-linked development package to Colab without explicit authorization. No new checkpoint resulted. Training plots show historical runs and the evaluation plot shows the new comparisons.
