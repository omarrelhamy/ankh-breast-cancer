# Project state — Ankh Bio

Updated: 2026-11-09 | Meeting review: 2026-11-10

## Verified in GitHub
- Private repository, source code, Sprint 1 report and research draft available.
- GitHub Actions run [42236194433](https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/42236194433) passed four existing unit tests (synthetic/unit scope).
- These tests **do not establish** a successful full-dataset model run, end-to-end prediction, or clinically relevant accuracy.

## Historical training and dataset notes (reported, not reverified here)
- Prepared CBIS-DDSM: 3,103 mammograms, 3,567 lesions. Lesion split counts: train 1,468 benign / 1,007 malignant; validation 214 / 174; test 428 / 276.
- Earlier smoke runs: YOLOv8s three epochs with val mAP@0.5 0.189; EfficientNet-B4 two epochs with F1 0.585 / AUC 0.648 (historically assessed on test data).
- **Later user-reported training**, following the original project setup: YOLOv8s detector mAP@0.5 0.296, recall 0.301; EfficientNet-B4 classifier F1 0.727, AUC 0.835; early stopping at epoch 17, best epoch 9.
- The precise split, metric provenance, saved weights, and complete logs for these later figures **have not been independently checked against the current GitHub repository**. Do not call them verified final test scores.

## Research and architecture
- Research proposal: YOLOv8x + EfficientNet-B4; actual reported detector experiments used **YOLOv8s** due to available GPU budget. These are not interchangeable runs.
- CLAHE -> lesion detection -> crop classification -> structured JSON is implemented in source but an end-to-end inference demonstration with current trained weights is not yet verified.
- Genomics (VCF/MAF), combiner, clinical-report writing, and dashboard remain pending.
- Imaging data CBIS-DDSM and genomic data TCGA-BRCA are **unpaired**. No evidence supports same-patient cross-modal validation; synthetic profiles must be labeled demonstrations only.
- TCGA-BRCA mutation files require a documented audit of open MAF vs accessible VCF sources.

## Blocking verification / evaluation risks
1. Check for global patient overlap across all source CSVs before validating metrics.
2. Existing training scripts automatically evaluate on a nominal test partition; change to explicit opt-in final evaluation in a tested code change.
3. Existing detector script may evaluate the in-memory last model rather than explicitly loading best.pt.
4. Verify mask alignment and lesion crop quality.
5. Record code commit, split manifest/hash, seed, thresholds, checkpoint SHA and full per-split metrics.
6. Confirm specification scope: bounding-box detection is not segmentation; a handful of mutations cannot automatically confirm breast cancer subtype.

## Presentation-safe description
"We completed foundational research and constructed the imaging training and inference code. Early smoke tests are verified in repository CI, and later trained-model metrics have been reported separately. We are validating the experiment evidence and data split while planning the genomic-input module. True image-genome linkage and the full application are not implemented or validated."

## Next work
- Complete dataset leakage/quality audit; freeze split manifest.
- Verify and archive full-run training logs + checkpoints in approved external storage (not GitHub).
- Fix test-evaluation behavior, add tests, evaluate final hold-out once.
- Confirm accessible genomic formats and implement parser with labeled fixtures.
- Build transparent, research-only rule-based combiner, then dashboard/reporting.
