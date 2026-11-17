# ANKH — academic milestones and active execution roadmap

**Updated: 17 November 2026.** This is the current *planning* view for the open experiment stack. Historical execution and metrics remain authoritative in [EXECUTION_STATE.md](EXECUTION_STATE.md) and [M3_RESULTS_AND_EVIDENCE.md](M3_RESULTS_AND_EVIDENCE.md). Engineering completion does not imply supervisor/client acceptance or clinical validation.

## Milestone register

| Requirement | Evidence and status | Remaining gate |
| --- | --- | --- |
| **Sprint 1 / M1 — foundations and dataset rationale** | Original [research DOCX](sprint-01/research_report.docx) and [Sprint report](sprint-01/sprint_report.pdf) are retained; YOLO/EfficientNet rationale and CBIS-DDSM/TCGA-BRCA feasibility documented | Confirm supervisor acceptance of Paper I/Sprint 1 deliverable |
| **M2 — data collection and preparation** | Original CBIS-DDSM imaging dataset prepared (3,103 mammograms / 3,567 lesions), patient separation checked, 80-mask engineering screen performed | Corrected **development-evaluation** cohort in draft PR #12 must pass real image-byte preflight; genomic data availability and provenance remain to be verified for M4 |
| **M3 — imaging baseline and comparison** | Original YOLOv8s and EfficientNet-B4 trained; ResNet-50 comparator evaluated; failed YOLO fine-tune archived; historical holdout executed once and frozen | Academic Paper II/presentation and supervisor review; no reuse of historical holdout for model selection |
| **M3 — optional improvement campaign (ACTIVE)** | Python/uv migration in PR #10; tiled comparison prepared in PR #11; 348-image development-cohort amendment in PR #12; one EfficientNet-B4 weight-decay training candidate prepared in PR #13 | Obtain accessible **free/academic GPU**, verify actual image/crop bytes, execute paired validation and bounded training; no new performance results yet |
| **M4 — genetic interpretation and final implementation** | Scope described in original client brief and project specification; **not implemented** | Obtain authorized variants, implement VCF reader/annotation/evidence rules, combine **independent** findings into a clearly limited report, implement dashboard and evaluate user journey |

## Frozen historical imaging measurements

Historical holdout (349 patients / 709 mammograms / 787 lesions): YOLO mAP@0.5 **0.2722**, detector fixed-operating-point F1 **0.2120**, EfficientNet-B4 annotated-crop F1 **0.6809**, end-to-end mammogram F1 **0.6284**. Original classifier development-validation F1 **0.7268** (405 lesion crops). These are **different tasks/cohorts** and must not be directly compared. Historical holdout is not a fresh test for later improved candidates. Preserve all historical checkpoints, source manifests, thresholds and results.

## Open PR order — do not merge without review/approval

1. [PR #10](https://github.com/omarrelhamy/ankh-breast-cancer/pull/10): Python/uv migration; based on `main`.
2. [PR #11](https://github.com/omarrelhamy/ankh-breast-cancer/pull/11): tiled-inference experiment; based on PR #10 branch.
3. [PR #12](https://github.com/omarrelhamy/ankh-breast-cancer/pull/12): amended validation cohort, 355 source UIDs → 348 unique mammograms, **405 lesions and 183 patients preserved**; based on PR #11 branch; original manifest retained.
4. [PR #13](https://github.com/omarrelhamy/ankh-breast-cancer/pull/13): bounded EfficientNet-B4 AdamW weight-decay experiment (1e-4 → 1e-3), prepared but **not trained**; based on PR #12 branch.

All four latest recorded PR source-check workflows were green when this roadmap was revised. This does not verify real-data GPU execution. Sequentially review/merge or rebase in dependency order; do not discard research provenance or commit mammograms, genetic records, private manifests or checkpoints.

## Execution sequence and exit criteria

1. **Free GPU/data gate:** Select an authorized free academic GPU route (university resources, Kaggle or reachable Colab); confirm the project environment works and stage/check genuine train/validation images, crop bytes, patient splits and checkpoint hashes. Avoid repeated attempts through the documented proxy CONNECT 403 route.
2. **Run already prepared experiments:** Execute PR #13's one controlled EfficientNet-B4 training experiment and PR #12/#11's one paired original-versus-tiled YOLO inference experiment. Save new checkpoints, outputs, metrics, timing, reproducibility evidence and uncertainty intervals in private persistent storage. Do not claim improvement from passing tests alone.
3. **Bounded follow-up:** Based on actual development evidence, prioritize classifier crop/augmentation/generalization and detector calcification recall; run only scientifically justified single-variable experiments within the agreed free-compute budget. Compare candidates on common development cohorts and fixed rules.
4. **Select and freeze imaging:** Retain the strongest defensible detector/classifier combination; document classification F1, detection recall, end-to-end image F1, failure analysis, confidence intervals and reproducibility. Final independent evaluation requires a truly unused patient-disjoint test cohort or external dataset; **do not reuse the historical frozen holdout to tune new candidates**. If no new independent cohort is available, state that limitation and seek supervisor agreement.
5. **Academic closure:** Reconcile Paper I and Paper II drafts with verified evidence; confirm required submission/presentation, segmentation expectations, acceptance threshold and supervisor review.
6. **M4:** Scope and build VCF variant parsing, provenance/annotation and evidence-level reports, then integrate with imaging outputs and the web dashboard. **No established same-patient linkage exists between CBIS-DDSM mammograms and proposed TCGA-BRCA variants.** An unrelated VCF may illustrate an independent evidence channel, not validate the image prediction or identify a tumor subtype.

## Scope decisions for Dr. Hisham and Eng. Paula

- The formal project specification gives an **example** F1 above 85% on hidden validation; the client meeting notes do **not** establish a universal industry standard. Confirm the intended target **and evaluation unit** (lesion crop vs whole mammogram), and request the cited ~0.89 publication.
- Confirm whether bounding boxes satisfy localization or if pixel segmentation is required.
- Clarify whether the M4 prototype may use independently sourced VCFs with explicitly labeled limitations, or whether matched-patient evidence is mandatory for claims of verification.
- Clarify approved VCF/MAF data source, gene/variant annotation standards, intended user report, and submission deadlines.

**Stop rule:** When configured GPU access or verified inputs are unavailable, record the exact blocker without claiming training or requesting repeated planning-only PRs. A reproducible academic prototype is not a clinically approved diagnostic device.
