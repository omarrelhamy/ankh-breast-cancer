# Project state

Updated: 2026-11-06

## Verified in this setup
- Original vision ZIP inspected and source imported without model changes.
- Existing research report and Sprint 1 report read.
- Repository documentation and workflow scaffolding prepared locally.
- GitHub account verified; private repository created at https://github.com/omarrelhamy/ankh-breast-cancer.
- Source upload and automated checks are in progress.

## Historical runs reported in supplied project notes
- Data preparation: 3,103 mammograms / 3,567 lesions.
- YOLOv8s, 3 epochs: validation mAP@0.5 0.189.
- EfficientNet-B4, 2 epochs: test F1 0.585 / AUC 0.648.
These are reported smoke tests. Logs, weights and split manifests have not been independently verified here. Prior test-set exposure must be disclosed in the new evaluation protocol.

## Next
1. Complete source upload and verify automated checks.
2. Run dependency-backed tests; audit patient overlap and mask quality.
3. Separate training/tuning from final test evaluation; add classifier resume.
4. Prepare Colab notebook and execute a reproducible baseline.

## Risks and open decisions
- Existing splitting logic does not enforce global patient isolation across all source CSVs.
- Mask fallback relies on image size and needs visual verification.
- Existing training scripts run test evaluation automatically.
- Dependencies specify lower bounds; record a tested environment before locking versions.
- Genomic data access and annotation strategy need verification.
- Segmentation and subtype validation scope need clarification against the client specification.
