# ANKH pretrained mammography evaluation | November 30, 2026

Frozen YOLOv8s and EfficientNet-B4 remain selected. Digital Eye YOLO11s increased fixed-threshold localization F1 with the BI-RADS 4–5 proposal filter, while overall lesion recall, calcification sensitivity and the full pipeline regressed. The hidden holdout stayed excluded. The 48-mammogram pilot is part of the 348-image development split.

## Matched detector results

All results use native development images, confidence-ordered one-to-one matching at IoU 0.50, confidence 0.05 and at most 10 proposals for the fixed-point F1. AP50 uses ranked proposals down to 0.001, subject to a cap of 100. The Digital Eye pilot modeled both released BI-RADS classes as box proposals, with a separate class-0 filter. BI-RADS 4–5 is a radiologic suspicion category. B4 and ResNet supply pathology-based scoring in the ANKH pipeline.

### Same 48 development mammograms

| Detector and proposal rule | F1 | AP50 | Masses matched | Calcifications matched | FP | FP/image |
|---|---:|---:|---:|---:|---:|---:|
| Frozen ANKH YOLOv8s | 0.2211 | 0.1906 | 16/24 | 6/32 | 121 | 2.52 |
| yolo8_s, all classes | 0.1831 | 0.0925 | 11/24 | 2/32 | 73 | 1.52 |
| yolo8_s, BI-RADS 4–5 | 0.2245 | 0.1538 | 9/24 | 2/32 | 31 | 0.65 |
| yolo11_s, all classes | 0.1695 | 0.1264 | 13/24 | 2/32 | 106 | 2.21 |
| yolo11_s, BI-RADS 4–5 | 0.2400 | 0.1746 | 10/24 | 2/32 | 32 | 0.67 |
| yolo11_m, all classes | 0.1491 | 0.0877 | 10/24 | 2/32 | 93 | 1.94 |
| yolo11_m, BI-RADS 4–5 | 0.1835 | 0.1645 | 8/24 | 2/32 | 43 | 0.90 |
| HD00 YOLOv5m, ROI | 0.0168 | 0.0007 | 0/24 | 1/32 | 62 | 1.29 |

### All 348 corrected development mammograms

| Detector and proposal rule | F1 | AP50 | Masses matched | Calcifications matched | FP | FP/image |
|---|---:|---:|---:|---:|---:|---:|
| Frozen ANKH YOLOv8s | 0.2040 | 0.2306 | 123/208 | 42/197 | 1048 | 3.01 |
| YOLO11s, all classes | 0.2009 | 0.1550 | 121/208 | 9/197 | 759 | 2.18 |
| YOLO11s, BI-RADS 4–5 | 0.2326 | 0.1569 | 80/208 | 5/197 | 241 | 0.69 |


YOLO11s with both classes matched 121 masses, versus 123 for frozen YOLO. With BI-RADS 4–5 proposals, it contributed 23 mass matches and two calcification matches unique to that detector across the full cohort. The preset fallback that uses external proposals only where frozen YOLO has none recovered four extra annotations and added 35 false positives. F1 stayed at 0.2040 when rounded to four decimals. Its AP uses the capped historical cache and is reported separately in the JSON. No complementary routing or further adaptation was selected.

## Image-level integration | 348 mammograms

The B4/ResNet blend equally averages the two pathology probabilities on each proposal, then takes the maximum across the mammogram. No proposal yields a zero score. All rows use the same locked 0.36 image cutoff. The two reused frozen caches matched proposal coordinates and confidence exactly for every development image.

| Pipeline | F1 | Malignant recall | Precision | TN / FP / FN / TP |
|---|---:|---:|---:|---|
| Frozen YOLO + frozen B4 | 0.6459 | 84.38% | 52.33% | 65 / 123 / 25 / 135 |
| Frozen YOLO + B4/ResNet | 0.6301 | 82.50% | 50.97% | 61 / 127 / 28 / 132 |
| YOLO11s + frozen B4 | 0.5648 | 61.25% | 52.41% | 99 / 89 / 62 / 98 |
| YOLO11s + frozen ResNet | 0.5584 | 61.25% | 51.31% | 95 / 93 / 62 / 98 |
| YOLO11s + B4/ResNet | 0.5609 | 61.88% | 51.30% | 94 / 94 / 61 / 99 |


[Real paired mammogram prediction overlays](https://chatgpt.com/library?file_id=libfile_38cbfb9ffe288191962d0644851f335a&account_id=personal). Gold marks annotations and blue marks predicted boxes.

## Independent B4 crop classifier | 405 development crops

Rebuilt the feature cache once from the verified 2,375 training and 405 development crops using the frozen B4 network. Four patient-grouped training folds selected L2 logistic regularization and a score cutoff using training-only out-of-fold predictions. The cutoff search preserved the number of malignant calls from frozen B4 on training crops. The development set was then scored once with the fitted head.

| Classifier | F1 | Malignant recall | Precision | AUC | TN / FP / FN / TP |
|---|---:|---:|---:|---:|---|
| Frozen B4 | 0.7268 | 80.59% | 66.18% | 0.8350 | 165 / 70 / 33 / 137 |
| Regularized B4 feature head | 0.7053 | 78.82% | 63.81% | 0.8316 | 159 / 76 / 36 / 134 |

The training folds selected C=0.001 and a cutoff of 0.245. The earlier ResNet (0.7547 F1) and fixed B4/ResNet blend (0.7578 F1) remain comparison references on the same annotated crops.


## Checkpoint provenance and isolation

- **Digital Eye for Mammography.** Release `shared-models.v2` identifies private anonymized KETEM as the mammography training dataset. Release SHA-256 values matched all three downloads. The repository lists GPL-3.0 for the project. The release gives no separate license statement for individual weight files. Different named training and evaluation datasets reduce leakage concerns. The private KETEM manifest was unavailable for patient-level overlap verification. The stored training size was 640 and class mapping was 0 = BI-RADS 4–5 and 1 = BI-RADS 1–2. The released modern-YOLO checkpoints do not specify a reproducible breast-crop or contrast recipe. This evaluation used native grayscale repeated over three channels and Ultralytics letterboxing at the stored size. [Project](https://github.com/cbddobvyz/digitaleye-mammography) · [Release and all weights](https://github.com/cbddobvyz/digitaleye-mammography/releases/tag/shared-models.v2) · [YOLO11s checkpoint](https://github.com/ddobvyz/digitaleye-mammography/releases/download/shared-models.v2/yolo11_s.pt)
- **HD00.** The card identifies RSNA Breast Cancer Detection and the checkpoint has one ROI class. The pinned Hugging Face LFS SHA-256 matched. The card specifies 1024 input. Its model repository gives no explicit model license or case split. The weak pilot stopped further inference. [Model and checkpoint](https://huggingface.co/HD00/breast_object_detection_yolov5/tree/880a6d9964fd0eb4a3f23ababb7941f4f10ca83d)
- **hab200.** Verified the two model files against LFS hashes and reviewed the pickle class lists without deserializing. The card describes a Digital Eye YOLO11s derivative and a MobileNetV3 U-Net. Fine-tuning dataset identity, patient split and model license are unreported. Its documented preprocessing crops borders, flips breasts, removes background and applies CLAHE. It was excluded from the measured comparison because CBIS-DDSM exposure could not be ruled out. [Pinned candidate](https://huggingface.co/hab200/Breast-Cancer-Mammogram-Detection-Segmentation/tree/5cb6b894bd55fb027800579555774aa6bac19b00)
- Loaded only the measured models in isolated user, PID and IPC namespaces with input weights read-only, socket creation and process execution blocked, and a narrow explicit `weights_only` allowlist. Rebuilt known architectures from trusted local package YAML and loaded tensor-only state strictly. No third-party checkpoint model object was run. Torch 2.8.0 CPU and Ultralytics 8.3.235 were used. The legacy runner uses the official YOLOv5 v7.0 source.

The selected [frozen YOLO and B4 checkpoints](https://drive.google.com/file/d/16Jk18_sOU9Xi5P6-xmqO92J3JUHh11gf/view) and [frozen ResNet reference](https://drive.google.com/file/d/1Cul1jzUdd0fcTPTNNXJITEdCTRWGY8iJ/view) are unchanged. PR #21 remains a draft.

[Aggregate measurements and checkpoint SHA-256 values](results/ankh_pretrained_mammography_2026_11_30.json)

[Experimental B4 head coefficients and scaler](https://chatgpt.com/library?file_id=libfile_697a97f15a4c8191af6982eb94db660d&account_id=personal)
