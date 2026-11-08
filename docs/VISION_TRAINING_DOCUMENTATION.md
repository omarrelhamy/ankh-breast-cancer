# Vision training methodology and milestone evidence
Updated 8 November 2026. Prepared for Omar Elhamy and Mohamed Rabie, UPEI Cairo.
University supervisor: Dr Hisham Hussein. Client representative: Eng Paula Kamel.

## 1. What is finished?
The first vision baseline has finished training. Detector and classifier best checkpoints were exported to a ZIP and successfully loaded in a fresh Colab runtime. ZIP integrity, checkpoint hashes, prepared manifest hash and patient isolation checks passed.

This is a trained baseline, not a fully evaluated final project. No completed final combined-pipeline test results have been verified. The validation-comparison/evaluation cell was prepared, but its execution was not confirmed before browser access expired. No new run or final evaluation was executed to produce this document.

## 2. Which data was actually used?
The real Kaggle dataset used by the original Grad Proj notebook:
awsaf49/cbis-ddsm-breast-cancer-image-dataset

It contains CBIS-DDSM mammograms, ROI annotations and pathology CSVs. The code reads:
- mass_case_description_train_set.csv
- mass_case_description_test_set.csv
- calc_case_description_train_set.csv
- calc_case_description_test_set.csv

Thus both mass and calcification cases in this Kaggle release were included. This is one image dataset release, not several independently evaluated datasets. No evidence establishes training on any other image dataset. No VCF or genomic data trained either model.

The screenshots supplied for the current milestone review do not assign a specific final dataset; they allow suitable legally available sources. The dataset choice here comes from the existing Colab work, not an invented client mandate.

The actual source audit found 3,568 lesion rows and 1,566 unique patients. Preparation produced 3,103 mammograms and 3,567 usable lesions. One lesion lacked a usable mask. Eighty masks used a resizing fallback; this remains a quality-review limitation.

## 3. What is a split and why was it changed?
Training data teaches the model. Validation data guides checkpoint/threshold selection and experiments. Test data assesses the selected frozen configuration; it must not be used to choose settings.

Multiple mammograms/views can belong to one patient. Their placement must follow the patient so closely related examples do not appear across groups.

We found 31 patient IDs in both source training and source test CSVs. We explicitly applied test-priority: all rows from an official test patient remain in test, including 83 rows originally marked training. Validation patients were then selected from the remaining eligible training patients with seed 42 and validation fraction 0.15. The code now rejects source overlap by default unless the reviewed policy is explicitly requested.

| Split | Patients | Mammograms | Benign crops | Malignant crops |
| --- | ---: | ---: | ---: | ---: |
| Train | 1,034 | 2,039 | 1,400 | 975 |
| Validation | 183 | 355 | 235 | 170 |
| Test | 349 | 709 | 475 | 312 |

Test mammogram count is derived from 3,103 total minus 2,039 train minus 355 validation. Patient counts describe the source split audit; usable-image exclusions should be checked when reporting per-patient evaluation cohorts.

Prepared manifest SHA256:
c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925

Historical smoke runs already inspected test metrics. Therefore the revised test cohort must not be described as a completely untouched external benchmark.

## 4. What happened to each image?
1. Load mammogram as grayscale.
2. Apply CLAHE, a local contrast enhancement.
3. Locate the ROI annotation and convert mask pixels into a bounding box.
4. Write the box in YOLO label format, with one class: lesion.
5. Pad the lesion box and save a crop for benign/malignant classification.
6. Read pathology from the CSV: BENIGN and BENIGN_WITHOUT_CALLBACK map to benign; MALIGNANT maps to malignant. Unknown values now raise an error.

Detector prepared images have longest side capped at 1,536 pixels and are JPEG encoded. Classifier crops are also JPEG encoded. These steps largely existed in the original ZIP. The clean restart chiefly repaired splitting, validation/test separation, resumability and evidence preservation; it did not introduce a new model architecture.

Four training annotation examples were visually reviewed. This does not prove every ROI mask is correct. Mask selection based on dimensions and fallback resizing still needs broader review.

## 5. How did we train?
Training ran in Google Colab on an NVIDIA Tesla T4 GPU. Both models started from pretrained weights and were fine-tuned on the mammogram training partition.

An epoch is one pass over the training examples. A batch is the group used for one parameter update. The loss measures prediction error; the optimizer adjusts weights to reduce it. Validation monitors generalization without updating weights.

### YOLOv8s detector
- Role: predict lesion locations.
- Initialization: pretrained yolov8s.pt.
- Training input size: 1,024; batch 8; 2 data workers.
- Maximum/finished total: 50 epochs.
- Runtime interruption: Drive saved 26 completed epochs; the restored run resumed from epoch 27 and completed the remaining 24.
- Observed optimizer: AdamW selected by Ultralytics automatic configuration.
- Best detector checkpoint saved separately from the last checkpoint.
- Validation: 355 mammograms with 405 annotated lesions.

### EfficientNet-B4 classifier
- Role: classify padded annotated lesion crops.
- Initialization: ImageNet pretrained EfficientNet-B4.
- Input: square padding, resize to 380 x 380, tensor conversion and ImageNet normalization.
- Training augmentation: horizontal/vertical flips, rotation up to 15 degrees, brightness/contrast variation.
- First 2 epochs: frozen feature backbone; subsequent epochs: fine-tuning.
- Batch 16; initial learning rate 0.0001.
- Optimizer: AdamW; weight decay 0.0001; cosine learning-rate schedule.
- Binary focal loss: gamma 2; alpha auto-derived from benign training share, approximately 0.589.
- Maximum: 30 epochs; early stopping patience 8.
- Actual: 17 epochs, with best displayed validation F1 at epoch 9.
- A threshold grid from 0.05 to 0.95 selects the validation F1 threshold for each epoch. Best checkpoint selection also uses validation F1.
- Selected classifier threshold: approximately 0.44.

These settings describe the repository training source and observed notebook command/logs. Original settings.json, detector args.yaml and environment snapshots are the authoritative run artifacts.

Dependency caveat: logs showed different torch versions across restoration/completion observations. Dependencies had lower bounds rather than a fully fixed environment. Preserve the export's environment snapshot and confirm compatibility; do not claim bitwise reproducibility across runtimes.

## 6. Measured results
| Component | Validation result | Interpretation |
| --- | --- | --- |
| YOLO | mAP50 0.2963; precision 0.4283; recall 0.3012 | Box detection performance at reported evaluation settings |
| EfficientNet, best displayed epoch | F1 0.727; AUC 0.835; recall 0.806 | Classification of annotated lesion crops, rounded notebook values |

These are not test scores, patient-level diagnostic accuracy or combined-pipeline performance. AUC 0.835 does not mean 83.5% accuracy. The low detector recall is a material limitation.

Classifier training explicitly printed: Validation complete. Test set was not evaluated.

Software checks are separate: nine tests passed in 15.81 seconds during the latest verified recovery. They cover selected loss, preparation, split and resume behavior; passing tests do not establish clinical performance.

Historical 3-epoch detector/2-epoch classifier smoke results used a different split and included test exposure. They should not be presented as a controlled before/after improvement comparison.

## 7. How does prediction work?
Original mammogram -> grayscale/CLAHE -> YOLO lesion boxes -> padded crops -> EfficientNet -> malignancy scores and predicted labels -> JSON and annotated image.

The pipeline retains at most ten detected lesions. No detections produces no_lesion_detected; that does not establish absence of cancer.

Inference currently uses full enhanced input while detector preparation capped image size, and inference crops remain in memory while training crops were JPEG encoded. Shared utilities do not guarantee identical pixel processing. These differences should be checked in the full evaluation.

## 8. Where are the trained models?
Under MyDrive/Ankh_Grad_Project:
- detector/yolov8s_baseline_v1/weights/best.pt
- classifier/efficientnet_b4_baseline_v1/best.pt
- exports/ankh_vision_baseline_v1.zip

A checkpoint contains the learned weights. The classifier best.pt also contains the decision threshold, class names and image size. The ZIP contains both best checkpoints, prediction source, requirements, environment and hash metadata. Prediction loads saved weights; it does not need retraining.

last.pt is used for interrupted-run recovery when its training state is present. Ultralytics strips optimizer state at completed detector training, so do not assume a completed last.pt retains resumable optimizer state.

After extracting the ZIP:
```bash
python -m pip install -r vision/requirements.txt
python vision/pipeline.py --image mammogram.jpg --detector models/detector_best.pt --classifier models/classifier_best.pt --out predictions
```
Model reload passed. A completed original-image prediction/demo and final pipeline evaluation remain unverified. Only load trusted checkpoint files.

## 9. Alignment with the newly supplied milestones
| Client milestone | Evidence and remaining work |
| --- | --- |
| 1. Literature review and learning | Prior research material exists. Training completion does not prove student understanding or a complete literature comparison; prepare an architecture/method review and explain the concepts. |
| 2. Data collection and preparation | Image dataset prepared and patient isolation verified. Full mask quality review and genetic dataset selection remain open. |
| 3. Model development and evaluation | Initial CNN models trained and baseline validation recorded. Controlled parameter/architecture comparisons, verified final evaluation and demonstrated predictions remain incomplete. |
| 4. Genetic verification and final implementation | VCF interpretation, matching assumptions, combined evaluation and application integration remain future work. |

The brief prioritizes malignancy prediction over precise tumour localization. YOLO is our chosen implementation stage; it is not a separately mandated client deliverable. The current EfficientNet accepts crops, so removing YOLO does not turn it into a whole-mammogram classifier. A full-mammogram classification alternative would need its own training/evaluation protocol.

The supplied brief states no numerical acceptance threshold. An 85% F1 figure mentioned previously is a project target, not an achieved result or a requirement established by these screenshots.

## 10. Remaining steps to freeze vision version 1
1. Inspect saved evaluation code and existing artifacts; verify it is saved and syntactically correct.
2. Run original-mammogram prediction examples using exported weights.
3. Compare a small, prespecified set of settings on validation patients; save the chosen settings before examining test results.
4. Run final assessment of crop classification and full-image pipeline separately. Include missed/no-detection images and false negatives, and state the image/patient unit clearly.
5. Save a results table, confusion matrix, representative successes/failures and limitations.
6. Package the selected configuration with the weights and prepare the supervisor demonstration.

“Final version 1” means selected and evaluated for this milestone. It does not mean no future improvements are possible.

## Evidence locations
- Notebook: https://colab.research.google.com/drive/1kUMBVHVUwW7908sYSQFzPERFxhz4u928
- Training source: ../vision/train_classifier.py, ../vision/train_detector.py, ../vision/prepare_data.py, ../vision/pipeline.py
- Observed results: ../experiments/2026-11-08-baseline-results.md
- Export instructions: MODEL_EXPORT.md
- Continuation/meeting checklist: MEETING_2026-11-09.md
- Changes are in fix/colab-clean-restart / PR #7; do not assume main contains all fixes until merge status is checked.
