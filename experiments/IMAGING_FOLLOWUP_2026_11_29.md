# ANKH imaging follow-up for November 29

The proposed zero-margin change scored F1 **0.6218** on 348 of 348 development mammograms. The archived 10% margin scored **0.6459** on the same cases. The earlier 0.7097 result was a 48-image pilot.

| Experiment | Reference | Candidate |
|---|---:|---:|
| Full development pipeline F1 / AUC | 0.6459 / 0.7115 | 0.6218 / 0.6908 |
| Fixed frozen B4 vs fusion F1 on 165 matching crops | 0.7771 | 0.7246 |
| Matched crop head F1, same held-out folds | 0.6944 enhanced only | 0.7246 original + enhanced |
| 48-image YOLO detection F1 | 0.2211 | 0.1843 |
| 48-image YOLO precision / recall | 0.1538 / 0.3929 | 0.1242 / 0.3571 |
| 48-image calcification hits | 6 / 32 | 6 / 32 |
| 48-image mass hits | 16 / 24 | 14 / 24 |

Pipeline confusion TN/FP/FN/TP moved from 65/123/25/135 to 51/137/26/134. Zero-margin scoring used frozen B4, existing YOLO proposals at confidence 0.05, max aggregation and case threshold 0.36. Every loaded original was verified against its SHA-256 fingerprint and native dimensions. The reference was replayed from the archived 10% scores. No holdout cases were loaded.

The fusion experiment concatenated frozen B4 embeddings of the exact same original and CLAHE-enhanced zero-margin crop for each one-to-one YOLO match at IoU ≥0.50. Five patient-grouped folds fit the scaler and logistic head inside each training fold. The experiment used the development cohort and measured conditional matched-crop performance. It provides no full-pipeline fusion score or independent validation. Fold heads are included for reproduction. The original-only head is included in the JSON comparison.

The first 80-image CPU attempt exited with code 137 during validation before saving a checkpoint. The retry saved the checkpoint before standalone batch-one validation. YOLO fine-tuning started from original YOLOv8s at 1024 and completed one local CPU epoch. Training used 40 distinct training patients, including 24 sampled from the smaller half of calcification-bearing cases, with 16 mass cases for balance. The first 22 layers were frozen. Color and geometry augmentation were disabled for this trial. The before/after evaluation used identical original images, confidence floor 0.01, top 10, retained confidence 0.05 and match IoU 0.50. Image pairs use green for annotations and orange for proposals. The fine-tuned checkpoint is an experimental artifact. The new checkpoint was rejected after it added 20 false positives, lost two mass matches and recovered no additional calcifications. The existing detector, B4 head and 10% margin remain the selected configuration. The candidate was not scored for aggregate mAP or a full-cohort pipeline metric.

The Drive connector and browser download recovered the inputs for local execution. CUDA remains unavailable in the workspace. The earlier automatic review rejected transfer of the patient-linked archive to Colab without explicit approval. This run used local CPU access and kept the holdout excluded. The prepared archive covers training detector images and labels but lacks paired native training originals for a separate fusion train/development experiment. The run used Python 3.12.14, PyTorch 2.15.0 CPU, scikit-learn 1.8.0 and Ultralytics 8.4.203. The meeting evidence includes numeric metrics, before/after visuals, and hashes.

Candidate detector SHA-256: `e365741e399626aabcc13b79e8f3f8c29322c0d6d2b5daf7f6478c9c5aa74388`.
