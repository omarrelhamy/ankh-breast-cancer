# Project state

Updated: 2026-11-06

## Verified in this setup
- Original vision ZIP inspected and source imported without model changes.
- Existing research report and Sprint 1 report read.
- Repository documentation and workflow scaffolding published to GitHub.
- GitHub account verified; private repository created at https://github.com/omarrelhamy/ankh-breast-cancer.
- Source and Sprint 1 drafts uploaded. Six issues created; issues #1–#4 linked to milestone M1.
- GitHub Actions run 42236194433 passed syntax checks and all four existing unit tests (4 passed in 2.40s).
- Evidence: https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/42236194433
- This checks synthetic data preparation and focal loss; full model training/inference has not been validated.

## Historical runs reported in supplied project notes
- Data preparation: 3,103 mammograms / 3,567 lesions.
- YOLOv8s, 3 epochs: validation mAP@0.5 0.189.
- EfficientNet-B4, 2 epochs: test F1 0.585 / AUC 0.648.
These are reported smoke tests. Logs, weights and split manifests have not been independently verified here. Prior test-set exposure must be disclosed in the new evaluation protocol.

## Next
1. Audit patient overlap and mask quality (issue #1).
2. Separate training/tuning from final test evaluation (issue #2).
3. Add classifier resume and clean Colab notebook (issue #3).
4. Execute a reproducible baseline (issue #4).

## Risks and open decisions
- Original split defect is fixed on fix/colab-clean-restart and in the working Colab ZIP; main retains the original source until PR #7 is merged.
- Mask fallback relies on image size and needs visual verification.
- Original automatic test evaluation is disabled in the restart scripts; final testing remains explicit.
- Dependencies specify lower bounds; record a tested environment before locking versions.
- Genomic data access and annotation strategy need verification.
- Segmentation and subtype validation scope need clarification against the client specification.

## Clean Colab restart — 6 November 2026
- T4 runtime restored; actual Kaggle dataset available.
- Actual source audit found 31 overlapping patients; explicit test-priority split resolves patient leakage (1034 train / 183 val / 349 test patients).
- Four training annotation examples reviewed visually. Full prepared-data rebuild completed: 3,103 mammograms / 3,567 lesions; processed split isolation passed.
- Processed lesions: train 1400 benign / 975 malignant; val 235 / 170; test 475 / 312. Manifest SHA256 c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925.
- Drive mount verified. Prepared-image ZIP, updated code ZIP, audit outputs and environment.txt saved to MyDrive/Ankh_Grad_Project.
- Colab code verification: 9 passed in 11.26s.
- YOLOv8s baseline started on T4: 50-epoch maximum, batch 8, imgsz 1024, 2039 train / 355 validation mammograms. EfficientNet-B4 30-epoch maximum and result charts queued afterward.
- Checkpoints and logs point to Drive. No new final model metrics claimed.
- Training scripts now default to validation-only evaluation and support resume. GitHub run 42240978517: 9 passed in 3.46s.
- See docs/COLAB_RESTART.md. No new full model performance claimed.

## Recovery and export update — 2026-11-06
Restored prepared data from Drive without repeating Kaggle download or processing. Manifest hash matched; patient isolation passed. Colab verification: 9 passed in 20.02s. Saved detector results confirmed 26 epochs; runtime resumed at epoch 27 and continues toward 50. Classifier remains queued. Full logs and checkpoints remain in Drive; notebook output is compact. Evidence/export steps are queued, not verified complete. See docs/MODEL_EXPORT.md for checkpoint locations and Sunday 8 November acceptance criteria. Final end-to-end testing and exported-model reload remain pending.
