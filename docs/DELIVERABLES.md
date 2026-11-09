# Sprint 1 deliverables

Our Sprint 1 report lists three tasks. The research and dataset selection are in the same report to avoid repeating information.

| Task | Deliverable | Progress |
| --- | --- | --- |
| Learn computer vision fundamentals | Research on CNNs, mammography, detection/classification and model choices | Written; ready for supervisor review |
| Choose datasets | CBIS-DDSM / TCGA-BRCA selection, preparation and missing image-genome pairing explained in the research report | Written; genomic file access still to be checked |
| Test YOLO and EfficientNet on mammograms | Annotated sample scans and corresponding predictions | Scripts and prior experiments exist; sample artifacts from saved weights still needed |

## Research report

The combined Sprint 1 report covers:
- Computer vision and CNN concepts.
- Existing breast cancer imaging methods.
- Why we chose YOLOv8 and EfficientNet-B4.
- CBIS-DDSM and TCGA-BRCA, including the dual-dataset gap.
- CLAHE and the training approach.
- Preliminary results, limitations and next steps.

The Word and PDF files were prepared for the meeting but have not yet been committed to the repository.

## Before the Sprint 1 review

- [x] Draft the combined research and dataset-selection report.
- [ ] Add verified sample predictions to the submission.
- [ ] Check the recorded results against training logs and checkpoint files.
- [ ] Complete real dates, task assignments and hours in the Sprint 1 report.
- [ ] Add the final approved report under `docs/sprint-01/`.

The next sprint in our original report calls for an imaging JSON output, a reader for genetic variants and a combined report. The imaging JSON is implemented in code; the remaining two are not.
