# Deliverables — current evidence

## Sprint 1

| Original task | Evidence available | Status |
| --- | --- | --- |
| **D1 — Computer vision and breast cancer detection research** | Consolidated literature/CNN/model selection report prepared as DOCX/PDF separately; Drive retains prior Sprint 1 and notes | Research written; final submission review pending |
| **D2 — Dataset selection** | Same consolidated report includes CBIS-DDSM, TCGA-BRCA, pairing gap, methodological limitations | Research written; genomic data acquisition and format still pending |
| **D3 — Test pretrained YOLO and EfficientNet on mammograms** | YOLO saved validation-batch predicted images, two trained checkpoints, logs, metrics and notebook-based reload validation | Partially evidenced; genuine two-stage sample original mammogram→JSON+annotated image still not confirmed |

D1 and D2 are one consolidated research deliverable, but remain separate rubric tasks. D3 needs independently demonstrable practical evidence.

## Milestone 2 data-preparation package

- Source audit: 3,568 case rows, 1,566 patients, 31 original patient overlaps.
- Cleaned split procedure: test-priority; 83 source-training rows reassigned.
- Prepared 3,103 mammograms, 3,567 lesions: train 2,375, val 405, test 787.
- Data ZIP, source/split JSON, manifest hash and visual inspection samples stored in Drive.
- Outstanding: QA on resized lesion masks and verification/selection of usable genomic variant data.

## Milestone 3 baseline package

- Saved Colab notebook and updated pipeline ZIP; nine tests passed.
- YOLOv8s training log/curves, 50-epoch results.csv, `best.pt` and `last.pt`.
- EfficientNet-B4 settings, validation metrics/history and `best.pt` / `last.pt` files.
- Export archive and saved confirmation that both model checkpoints can be reloaded.
- Outstanding: actual unified sample inference, final holdout evaluation, error analysis and improvements. **Do not label validation results as final test scores**.

## Milestone 4

VCF/MAF mutation reader, genomic interpretation, cross-modal research combiner and dashboard are **not implemented**.

The [Drive/GitHub audit](DRIVE_GITHUB_AUDIT_2026-11-09.md) documents discrepancies and evidence locations. Do not mark any additional deliverable complete without supporting files and a reproducible demonstration.
