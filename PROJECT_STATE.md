# Project notes

Last updated: 9 November 2026

## What we've done

We selected CBIS-DDSM for mammogram images and TCGA-BRCA as the genomic dataset to investigate. The earlier CBIS-DDSM preparation run reported 3,103 images and 3,567 lesions. The dataset was split for training, validation and testing, but we still need to check for patients appearing in more than one split.

The vision code includes:
- CLAHE preprocessing.
- YOLOv8 lesion detection.
- EfficientNet-B4 benign/malignant classification with focal loss.
- A prediction script that outputs JSON and an annotated image.

An earlier GitHub Actions run passed all four existing unit tests: [run 42236194433](https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/42236194433). These are code tests, not proof of model accuracy.

## Training results recorded so far

| Experiment | Reported result |
| --- | --- |
| Early YOLOv8s smoke test (3 epochs) | Validation mAP@0.5: 0.189 |
| Early EfficientNet-B4 smoke test (2 epochs) | F1: 0.585; AUC: 0.648 (test data was used) |
| Later YOLOv8s run | mAP@0.5: 0.296; recall: 0.301 |
| Later EfficientNet-B4 run | F1: 0.727; AUC: 0.835; stopped at epoch 17; best checkpoint at epoch 9 |

The later results came from the project's training updates. We haven't checked the complete saved logs, weights or exact evaluation splits in this repository. We should confirm those before using the numbers as final results. The 85% F1 figure in the specification is a target, not an achieved score.

## Problems we're working on

1. **Dataset split:** check patient overlap across the original case files. Some ROI masks were resized during preparation and should be inspected.
2. **Training evidence:** collect the logs, best checkpoint files, settings and package versions from Colab.
3. **Evaluation:** use validation data for tuning and keep a final test set separate. [PR #8](https://github.com/omarrelhamy/ankh-breast-cancer/pull/8) proposes changes, but hasn't been tested or merged.
4. **Sample results:** run the saved models on a few mammograms and export the annotated images and JSON.
5. **Genomic data:** check what files are accessible from TCGA-BRCA. Public mutation files may be MAF rather than VCF.

## A few decisions still needed

- The client meeting notes focus on malignant/benign classification, while the project specification also mentions segmentation. We need to confirm whether pixel-level segmentation is required.
- CBIS-DDSM and TCGA-BRCA do not supply a verified paired image/VCF cohort. We can demonstrate integration with clearly simulated combinations, but this does not verify a cancer subtype.
- We should agree on what the client expects the final genetic verification step to mean.

## What to do next

1. Submit the consolidated Sprint 1 research and dataset-selection report.
2. Verify dataset splits and saved training runs.
3. Produce actual sample mammogram predictions for Sprint 1's third deliverable.
4. Test the evaluation fix and establish a reliable model baseline.
5. Investigate genomic file access, then begin the parser and integration work.

The genomic parser, report combiner and dashboard have not been implemented.
