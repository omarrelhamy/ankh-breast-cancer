# Project state

Updated: 2026-11-06

## Verified in this setup
- Patient-split safeguards added: preparation rejects official train/test patient overlap and image groups assigned to multiple splits before writing outputs. Complete local suite: **9 passed in 4.40s**, including same-seed manifest reproducibility; syntax check passed. Synthetic fixtures only; no training or real-data validation.
- Guided local verification on 2026-11-06: syntax check passed; verbose vision tests reported **4 passed in 1.89s** on Python 3.11.17. A separate synthetic overlapping-patient check reproduced train/test leakage; no real dataset, training, or trained-model inference was used. See docs/VERIFICATION.md.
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
- Preparation now rejects patient overlap across official train/test source CSVs; the actual dataset still needs an overlap and mask-quality audit.
- Mask fallback relies on image size and needs visual verification.
- Existing training scripts run test evaluation automatically.
- Dependencies specify lower bounds; record a tested environment before locking versions.
- Genomic data access and annotation strategy need verification.
- Segmentation and subtype validation scope need clarification against the client specification.
