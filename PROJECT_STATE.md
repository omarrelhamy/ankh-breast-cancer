# Project state — 9 November 2026

## Completed or evidenced

**Research:** Literature/CNN fundamentals and dataset selection documented. Consolidated Sprint 1 report prepared separately.

**Data preparation:** The Colab run processed CBIS-DDSM into **3,103 mammograms and 3,567 lesions** with CLAHE, detector boxes, and classifier crops. The source audit found 31 original train/test overlapping patient IDs; the updated Colab code reassigned 83 rows under a test-priority policy and asserted that the final manifest contains no patient across splits. Final cleaned lesion counts:

| Split | Benign | Malignant | Total |
| --- | ---: | ---: | ---: |
| Train | 1,400 | 975 | 2,375 |
| Validation | 235 | 170 | 405 |
| Test | 475 | 312 | 787 |

Prepared manifest SHA-256: `c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925`. One lesion mask was missing and 80 were resized; visual quality review remains.

**Training:** Two preliminary models trained using the clean data:

| Model | Evidence | Result type |
| --- | --- | --- |
| YOLOv8s detector | 50-row results.csv, logs, checkpoints | Epoch 50 **validation** mAP@0.5 0.30094; recall 0.29630 |
| EfficientNet-B4 classifier | Saved metrics/history, `best.pt`, settings | Best **validation** F1 0.726790; AUC 0.835019; epoch 9 selected; stopped at epoch 17; threshold 0.44 |

The classifier's saved run uses batch 16, LR 0.0001, focal gamma 2, initial backbone freeze 2 epochs, patience 8, and `evaluate_test=false`. The detector run uses YOLOv8s, image size 1024, batch 8, 50 epochs.

Colab reports **9 passed unit tests** and successfully verified ZIP/model hashes and both checkpoint reloads. Earlier GitHub Actions passed **4 tests** on older code. Both experiments are archived in Drive.

## Not complete

- Actual final holdout/test metrics and an evaluated end-to-end YOLO→EfficientNet→JSON+annotated-image demonstration.
- Full QA of 80 resized masks and final performance analysis.
- Genomics file-format/access decision (TCGA-BRCA MAF vs VCF), variant parser, fusion logic, clinical substantiation and dashboard.
- 85% F1 target: **not achieved on the reported validation result**.

## Synchronization

PR #9 reconciles the archived preprocessing and trainer code and introduces a GitHub-backed Colab notebook.
Both Drive `best.pt` downloads matched the original SHA-256 fingerprints and loaded with the updated
pipeline on CPU. The historical Colab result establishes the original manifest hash and split checks.
The mounted Colab audit is the independent check against the current full prepared ZIP.

The training scripts use validation for model selection and expose no test-evaluation switch. A separate
frozen final-test protocol remains open. The original notebook's final evaluation cell has no saved output.

See the [full reconciliation and artifact links](docs/DRIVE_GITHUB_AUDIT_2026-11-09.md).

## Immediate work

1. Run steps 5–7 and 11 of the replacement notebook with the mounted prepared ZIP and original CBIS-DDSM JPEGs.
2. Check resized annotation masks and export/revalidate manifest integrity.
3. Run real original mammograms with the saved best checkpoints to produce demonstration JPEG+JSON.
4. Choose confidence and classification thresholds on validation and perform final test **once**.
5. Begin the genomic data reader after resolving file access and acceptable integration scope.
