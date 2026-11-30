# Training mask identity and crop context | November 30

The [executed Colab notebook](https://colab.research.google.com/drive/1kUMBVHVUwW7908sYSQFzPERFxhz4u928#scrollTo=4yAd60NPLJex) uses version 1 of the original Kaggle archive, the two official training case tables and dicom_info.csv. It compares the mask chosen by the historical size/series heuristic with the DICOM series description and the lesion-specific patient, side, view and abnormality identifier recorded in the case path.

All 2,375 resolved training rows selected a DICOM instance described as an ROI mask and matched the source case identifier. Of those, 2,319 matched native dimensions and 56 required resizing. One additional source row had no usable candidate, consistent with the 2,375 prepared rows. Both axes scaled by approximately 1.149 in the 56 fallbacks. None differed between axes by more than 1%. Source identity and uniform scaling do not establish pixel registration or orientation. This evidence supplies no basis for relabeling those 56 images.

The same T4 session loaded the SHA-256-verified original EfficientNet-B4 and evaluated all 405 development crops, each with its prepared context and with one twelfth removed from each edge. Both views used the checkpoint preprocessing and cutoff. The arithmetic mean combined their probabilities. No fitting took place.

| Input | TN | FP | FN | TP | F1 | ROC AUC |
|---|---:|---:|---:|---:|---:|---:|
| Prepared crop | 165 | 70 | 33 | 137 | .726790 | .835019 |
| Tighter crop | 165 | 70 | 42 | 128 | .695652 | .825882 |
| Mean of both | 162 | 73 | 36 | 134 | .710875 | .838673 |

Keep the prepared context. These are annotated-crop results. The experiment does not establish the effect of changing padding on YOLO proposals. The executed notebook saved the paired scores and source-instance audit under Ankh_Grad_Project/reports/crop_context_20261130 in Drive. The original weights remain selected.