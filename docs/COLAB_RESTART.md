# Colab restart — what changed and why

We still use the original architecture and the same Kaggle CBIS-DDSM dataset:
CLAHE → YOLOv8s lesion detection → EfficientNet-B4 benign/malignant classification.

## Actual dataset audit (6 November 2026)

The combined mass and calcification source CSVs contain 3,568 lesion rows from 1,566 unique patients. Their official source lists share 31 patients. All observed pathology values are recognized: BENIGN, BENIGN_WITHOUT_CALLBACK and MALIGNANT. No mammogram series UID has conflicting official source splits.

The explicit `test-priority` policy preserves every official test patient in test and moves 83 additional source-training rows for those patients into test. Validation is sampled only from the remaining patients, using seed 42. The resulting patient counts are train 1,034; validation 183; test 349. These are source-level counts before a missing-mask exclusion, not final processed-lesion counts.

The default preparation policy stops on overlap. Selecting `--overlap-policy test-priority` is deliberate and recorded in `split_audit.json`. Existing output manifests cannot be overwritten silently. Unexpected pathology labels and conflicting image splits are rejected.

Four real training examples were displayed with their source masks, bounding boxes and classifier crops, covering both mass/calcification and benign/malignant labels. This sample review does not certify every annotation. Resized-mask fallback still needs further review.

## Training changes

- Ordinary training evaluates validation only. Final test evaluation requires an explicit `--evaluate-test` flag.
- Classifier saves `last.pt` after each epoch, including optimizer, scheduler, scaler and random states. Resume rejects changed key settings or manifest hash.
- YOLO supports resuming from its interrupted `last.pt`.
- Classifier no longer drops the final partial training batch; its frozen backbone keeps batch-normalization statistics fixed.
- The notebook directs model checkpoints to a dedicated Google Drive folder. Drive authorization and successful backups must be verified before training.

## Evidence

[Source checks](https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/42240978517) passed **9 tests in 3.46 seconds**. The resume regression compares a tiny CPU model trained continuously against the same run interrupted after epoch one and resumed; final weights and history match exactly. No test directory exists in that fixture, so accidentally reading test data would fail it.

These are code checks, not model performance results. The longer real-data training runs have not completed in this restart. Earlier short-run test-set exposure is disclosed; the reused test cohort is not a newly unseen external benchmark.

Working notebook: https://colab.research.google.com/drive/1kUMBVHVUwW7908sYSQFzPERFxhz4u928

## Completed preparation

The corrected full run completed: 3,103 mammograms and 3,567 lesions. Processed lesions: train 1,400 benign / 975 malignant; validation 235 / 170; test 475 / 312. The processed manifest check confirmed each patient belongs to one split. Manifest SHA-256: `c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925`.

Google Drive mount and backup completion are verified. The prepared-image archive, updated source ZIP, audit outputs and environment.txt were saved under MyDrive/Ankh_Grad_Project. Colab ran all nine code tests successfully in 11.26s. YOLOv8s has started training on the T4 (50-epoch maximum, batch 8, 1024px input); EfficientNet-B4 (30-epoch maximum) and validation charts are queued afterward. Neither run has completed yet. No new final performance result is claimed.

Two review agents checked the training scripts and split policy. Notebook training cells now mark completed runs so rerunning the notebook skips them rather than trying to resume a finished/early-stopped experiment. YOLO and classifier weights stay separate; use best.pt for inference and last.pt to resume interruptions.
