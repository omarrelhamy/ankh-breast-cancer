# Deliverables and verification status

**Review date:** November 10, 2026. This ledger distinguishes academic artifacts from functioning and verified code.

| ID | Deliverable | Status | Evidence / caveat |
| --- | --- | --- | --- |
| S1-D1 | Computer vision fundamentals, mammography challenges, architecture and model rationale | **Research draft complete; updated submission prepared** | Existing docs/sprint-01/research_report.docx; updated meeting DOCX supplied separately |
| S1-D2 | Dataset selection and rationale | **Research complete, data split audit pending** | CBIS-DDSM / TCGA-BRCA; reported counts in PROJECT_STATE.md |
| S1-D3 | Pretrained model sample tests | **Smoke-test evidence only verified** | Four CI tests, historical model smoke runs; final demonstration pending |
| M1-R1 | Dual-dataset gap and genomics access feasibility | **Research brief prepared; acquisition not completed** | Updated Milestone 1 document supplied separately; no shared patients across CBIS-DDSM/TCGA-BRCA |
| M1-R2 | Image-model training progress | **Reported, not independently reverified** | Latest reported F1 / AUC / mAP and recall recorded in PROJECT_STATE.md |
| S2-D1 | Stable vision imaging JSON | **Code implemented; runtime with trained weights unverified** | vision/pipeline.py |
| S2-D2 | VCF mutation reader | **Pending** | Access/format audit needed before parsing |
| S2-D3 | Unified report / combiner | **Pending** | Rule-based demonstration only without paired cohorts |
| Later | Dashboard / cloud deployment | **Pending** | No finished user-facing system |

## Critical research distinctions

- The initial report proposed YOLOv8x; actual working model reports use YOLOv8s. State the GPU-driven substitution.
- Bounding boxes from YOLO do not constitute validated pixelwise segmentation.
- Do not present 85% F1 as achieved; this is an acceptance target.
- Do not present artificially paired scans and VCF variants as real-patient cross-modal evidence.
- Many TCGA open mutation data products are MAF rather than raw open VCF; exact accessibility must be checked on GDC.
- A gene hit does not independently validate a molecular breast-cancer subtype.

## Submission checklist

- [x] Academic Sprint 1 research artifact prepared
- [x] Milestone 1 dual-dataset gap/feasibility artifact prepared
- [ ] Link final submitted versions of the documents under docs/
- [ ] Attach run logs, manifest hashes and checkpoint links
- [ ] Verify split integrity and update CI evidence
- [ ] Obtain supervisor sign-off on genomic demonstration and segmentation scope
