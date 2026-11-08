# Baseline training results — observed 8 November 2026

Source: saved output in Grad Proj - Clean Restart, https://colab.research.google.com/drive/1kUMBVHVUwW7908sYSQFzPERFxhz4u928 . No new training or final test evaluation was executed during this observation.

## Detector
YOLOv8s finished its remaining 24 epochs after resuming at epoch 27, completing the planned 50 total. Best checkpoint validation reported mAP50 0.2963, precision 0.4283, recall 0.3012. These are lesion detection validation metrics, not patient cancer accuracy. Low recall remains a major limitation.

## Classifier
EfficientNet-B4 stopped early after epoch 17. Best displayed validation F1 was 0.727 at epoch 9, AUC 0.835, recall 0.806, threshold 0.44 (rounded notebook values). The training log explicitly states that the test set was not evaluated. Classification used annotated lesion crops; these scores are not combined pipeline performance.

## Export
Saved notebook output confirms EXPORTED: MyDrive/Ankh_Grad_Project/exports/ankh_vision_baseline_v1.zip. The guarded export checks both completion markers and checkpoint files and runs ZIP integrity validation before replacing the destination. This observation verifies the saved success output, not a fresh download/reload of the archive.

The package includes models/detector_best.pt, models/classifier_best.pt, vision source, requirements, environment snapshot, metadata with hashes and available reports. No dataset images are included. See ../docs/MODEL_EXPORT.md for inference instructions.

## Remaining acceptance checks
- Freshly load the exported checkpoints and run an original-image prediction smoke test.
- Review validation predictions and missed lesions; freeze chosen baseline settings.
- Evaluate the frozen detector, classifier and complete pipeline separately on test data; disclose historical test exposure.
- Fix/report any training versus inference preprocessing discrepancies and mask alignment uncertainties.
- Capture representative errors as well as successes. Do not claim the 85% F1 target was reached.

Dependency caveat: completion logs show torch 2.14.1+cu130, whereas the earlier runtime used 2.11.0+cu130. The runtime restoration installed lower-bounded dependencies. Treat the exact environment snapshot as part of this run and verify reload compatibility before delivery.
