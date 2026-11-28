# November 29 imaging architecture follow-up

## Development audit

Box short sides are in pixels. The input columns use the aspect-preserving resize before padding. The 1024 input retained a median 20% of the native axis length on the 348-image cohort.

| Split and lesion type | Lesions | Native median | Prepared at 1536 | YOLO at 1024 | Under 32 px at 1024 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Train calcification | 1,292 | 249 | 75.8 | 50.5 | 421 |
| Train mass | 1,083 | 282 | 83.0 | 55.3 | 86 |
| Development calcification | 197 | 233 | 69.3 | 46.2 | 70 |
| Development mass | 208 | 292 | 84.9 | 56.6 | 13 |

The original 1024 detector replay at confidence .05, IoU .50 and top 10 gave F1 **.20396**, 165 TP / 1,048 FP / 240 FN and **3.011 FP per mammogram** on 348 images. Calcification recall was **42/197 (21.3%)** versus **123/208 (59.1%)** for masses. Of 23 calcification boxes under 16 px, 2 matched. Only 11 of 70 calcification boxes at least 64 px matched, so coarse resolution is one constraint and does not explain the entire subtype gap. For 90 calcification annotations the best retained box had IoU below .10. Another 26 had no retained proposal. Historical detector mAP50 **.29565** and mAP50–95 **.12466** came from the earlier 355-entry validation export. The .05/top-10 cache cannot recompute low-confidence mAP on the 348-image cohort.

- **Confirmed incomplete annotation.** One original training mammogram was still used with two valid labels after an unusable mask excluded its third source annotation. The new patch and global training inputs exclude that source image using the hash-verified exclusion record. The two separately verified B4 annotation crops remain eligible. The frozen baseline inputs and checkpoints retain their original identities.
- **Confirmed development aliases.** Seven duplicate image aliases reduced 355 entries to 348 images. The corrected development loader verifies the manifest identity, retains all 405 lesion rows, and rejects conflicting cached predictions across aliases.
- **Geometry checks.** Across 40 prepared train and 48 prepared development images, all 106 label boxes matched their native manifest boxes within .0044 px. All 48 available native/prepared pairs reproduced the prepared decoded pixels, had identity EXIF orientation, and retained identical resized content under square and rectangular Ultralytics letterboxing. Padding differed by up to 320 pixels. All 65 accessible train/development rows in the archived resized-mask review matched the recorded box. Fresh mask-by-mask anatomical verification was unavailable because the scoped archive contains mammograms and crops without source masks.
- **Training distribution.** Historical detector training included 2,039 lesion-bearing images and zero explicit background images. Calcs outnumbered masses 1,292 to 1,083, with a much larger fraction of small boxes. Training resized through a 1536 JPEG before the 1024 loader, with mosaic and scale jitter, while native inference resized directly and used rectangular padding. This is a verified preprocessing difference and its independent effect remains unmeasured.
- **Losses.** From YOLO epoch 36 to 50, train box/class/DFL loss fell 1.907/2.266/1.834 → 1.714/1.881/1.742 while validation box/DFL loss rose 2.097/2.015 → 2.148/2.071. AP50 peaked at .3051 at epoch 48 in the saved training CSV. The two head-only epochs recorded training losses and had no paired validation-loss series. The original B4 training loss fell .0595 → .0513 from epoch 9 to 17 as validation F1 fell .727 → .707. Its archived log records validation F1/AUC and does not provide a numerical validation-loss series.

[Geometry, subtype and loss data](results/architecture_audit_2026_11_29.json) · [Historical validation evaluator](https://drive.google.com/file/d/1ol3YhchsOcsI0Ch5RgF5WpHnPuR3jQs-/view)

## Classifier replay and staged training

Verified every archived crop against its saved digest and partition/class membership. Training comprises **2,375** crops, 1,400 benign and 975 malignant. Calcification labels are 852 benign/440 malignant and mass labels are 548/535. Training and evaluation crop preprocessing uses CLAHE crops, black square padding, resolution 380 and ImageNet normalization. The frozen replay retains each comparator's existing threshold.

| 405 development crops | All F1 | Calcification F1 | Mass F1 | All AUC |
| --- | ---: | ---: | ---: | ---: |
| Frozen B4, .44 | .7268 | .6821 | .7647 | .8350 |
| ResNet-50, .48 | .7547 | .7545 | .7549 | .8573 |
| Equal-weight B4/ResNet, .48 | .7578 | .7284 | .7831 | .8673 |

The GPU runner reconstructs the 2,375/405 verified cohorts, starts with the frozen B4 weights, trains the last two feature blocks and then unfreezes the final four blocks with a lower backbone learning rate. It trains with the existing focal loss and augmentations, records train and validation loss, and preserves fixed .44 subtype metrics. It advances to the 348-image pipeline only if the best expanded-backbone checkpoint reaches the existing ensemble F1 and preserves calcification F1. The training and full-image retest are pending CUDA. The staged block settings and crop archive checks were exercised locally.

## Global mammogram branch, executed

A frozen B4 backbone produced 192-pixel whole-mammogram embeddings. Logistic heads used 40 available pilot training mammograms plus training folds of the development cohort. Five outer patient-grouped folds produced all 348 scored calls. Three patient-grouped inner folds supplied global predictions for fusion and threshold calibration. The fusion used the global probability, the unchanged local maximum and a no-proposal indicator. The rescue-only rule was explored after the first fusion result. It kept baseline positives and used a calibration budget of up to 5% of benign baseline-negative cases.

| Full development pipeline | F1 | TP | FP | FN | Recovered baseline FN | Lost baseline TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Frozen local-only | .6459 | 135 | 123 | 25 | — | — |
| Global-only | .6348 | 133 | 126 | 27 | 20 | 22 |
| Global and local fusion | .6667 | 125 | 90 | 35 | 2 | 12 |
| Exploratory rescue-only | .6492 | 136 | 123 | 24 | 1 | 0 |

Fusion F1 delta had a 95% paired patient bootstrap interval of **−.0132 to +.0575** and malignant recall fell from .8438 to .7813. Rescue-only recovered one of 14 baseline false-negative malignant mammograms with zero retained detector proposals and added zero benign positives. Its paired development interval was **.0000 to +.0102**. These are out-of-fold development estimates, using 40 separate training mammograms and reused development data for fitting inside folds. Both policies remain research results. There is no single deployed fold head or candidate checkpoint.

[Global/local aggregate results](results/global_local_2026_11_29.json)

## Detector experiment, staged

The verified detector candidate appends a stride-4 layer to the original P3–P5 YOLOv8s topology. Native 1024 patches preserve lesion detail at one source pixel per input pixel. The added head starts with fresh parameters. Original backbone, neck, box-distribution layer and three detection branches are transferred exactly. An actual-checkpoint CPU smoke forward produced bit-identical original heads after extension, with strides 4/8/16/32 and 11,670,196 parameters versus 11,135,987. The GPU runner samples training patients equally by target lesion subtype and mines off-annotation baseline proposals as candidate hard negatives, excluding any patch near a known annotation. Exhaustive benign tissue annotation is unavailable. This is a patch-trained experiment, with one paired full-mammogram comparison after a 48-image development gate for calcification recall, F1, AP50 and false positives per image. The result would measure the combination of patch training and architecture.

The browser reached Google sign-in for the existing Colab notebook. Local CUDA is unavailable. The recovered native-image archive covers development only. P2 also requires native train originals from the existing CBIS-DDSM source. There was no P2 or B4 backbone training, and no expensive CPU training. Full detector mAP on the corrected cohort and candidate GPU metrics remain pending. No input or model from the hidden holdout was evaluated.

Run the entry points in the existing project environment:

- `python -m vision.architecture_audit --help` rebuilds the audit and figure from the frozen manifests, archived crop and image sets, cached predictions and historical logs.
- `python -m vision.global_local --help` reproduces the whole-image feasibility run. Use the same 40 prepared training images selected by `vision.resume_detector`; feature fitting and calibration are patient-grouped.
- `python -m vision.native_p2 --help` expects the frozen YOLO and B4 paths, both manifests, the SHA-verified development archive, the original raw training JPEG series root, and the archived `excluded_source_rows.json`.
- `python -m vision.staged_b4 --help` expects the archived scoped crop package, frozen B4, both manifests, the archived local prediction cache and the SHA-verified native development archive.

The selected checkpoints remain original YOLOv8s `108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5` and original EfficientNet-B4 `7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa`.

[Original checkpoint export](https://drive.google.com/file/d/16Jk18_sOU9Xi5P6-xmqO92J3JUHh11gf/view) · [Archived mask exclusion record](https://drive.google.com/file/d/14_s8-nwU37fVuSGFc1nKDUYi0aSioh5X/view)
