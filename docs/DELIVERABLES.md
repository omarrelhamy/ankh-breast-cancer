# Sprint 1 deliverables — canonical submission structure

**Updated:** 9 November 2026. Milestone 1 in the client meeting notes means **literature review and learning**. It is not a separate dataset-gap report.

The original Sprint 1 report lists three tasks. To avoid duplicated prose, **Deliverables 1 and 2 are compiled into one consolidated research document**; they remain distinct rows for grading and traceability.

| Original task | What must be shown | Evidence status |
|---|---|---|
| S1-D1: Learn computer vision and explain breast cancer detection | CNNs, convolutions/filters, residual/skip connections, classification vs detection vs segmentation, literature, YOLOv8 and EfficientNet-B4 rationale | **Consolidated research DOCX/PDF prepared for meeting; not yet uploaded as binary to GitHub** |
| S1-D2: Find and select datasets | CBIS-DDSM and TCGA-BRCA, rationale, preparation and **dual-dataset patient linkage gap**, VCF/MAF limitations | **Part of same consolidated research deliverable; no second standalone milestone document** |
| S1-D3: Test pretrained model pipeline on sample mammograms | Real non-sensitive annotated image(s), predicted labels, inference JSON and reproducible command | **Code and historical experiments exist; sample artifacts from current trained weights still require verification** |

## Research content placement
1. Computer vision fundamentals and CNN concepts.
2. Mammographic imaging and prior model literature.
3. YOLOv8 detector / EfficientNet-B4 classifier rationale.
4. Dataset selection **including the dual-dataset gap in the research document**.
5. Actual CLAHE preprocessing from source code; methods and preliminary model results.
6. Limitations, evidence boundaries and next steps.

## Provenance rules
- CLAHE **is implemented**: `vision/common.py` defines `apply_clahe` with OpenCV, default clip limit 2.0 and tile grid 8×8; `vision/prepare_data.py` applies it to exported images/crops; `vision/pipeline.py` uses it for inference.
- Design paper proposed YOLOv8x. Later reported training used YOLOv8s due to resource limits; do not mix their results.
- Reported F1 0.727, AUC 0.835, detection mAP@0.5 0.296 and recall 0.301 still need run-log/checkpoint/split provenance.
- We selected **unpaired CBIS-DDSM and TCGA-BRCA**. No verified patient linkage; synthetic combinations demonstrate software behavior, not genetic validation.
- The formal spec mentions segmentation and subtype validation; client meeting notes prioritize classification. Confirm scope rather than silently treating detection boxes as segmentation.

## Before marking Sprint 1 fully complete
- [x] Write integrated research & selection content.
- [ ] Add exact academic binary report to `docs/sprint-01/` after final supervisor review.
- [ ] Attach actual sample annotation(s), JSON and runnable commands.
- [ ] Verify data split and training evidence; archive run artifacts outside GitHub.
- [ ] Correct dates and verified work hours in the Sprint 1 progress report.

**Next Sprint:** structured vision JSON (source implemented, needs weights-based verification), genomic file reader (not implemented), rule-based joint research report (not implemented).