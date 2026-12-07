# ANKH — imaging technical closure (14 November 2026)

## Status
**TECHNICAL EVALUATION COMPLETE — STOP.**
Selected: original YOLOv8s + original EfficientNet-B4. ResNet-50 remains archived.
One authorized frozen heldout evaluation completed; no training, architecture change, dataset rebuild, test-based threshold selection or extra experiment occurred during technical closure. The subsequent repository handoff changes documentation and dependency declarations only.
Research prototype only; no clinical-validation claim.

## Branch and provenance
- Current branch: `main`, inspected at `c88280be0c7335eee617d158e1f670037d13a062` before this handoff.
- PR [#9](https://github.com/omarrelhamy/ankh-breast-cancer/pull/9) was already merged on 14 November 2026; its head is an ancestor of inspected main. No duplicate merge was performed.
- Verification branch `verify/imaging-baseline-2026-11-13` is an ancestor of inspected main (0 ahead, 5 behind). It is preserved as historical provenance.
- Resumed from `1284a50`; pre-holdout record committed at `c024ea082a429b7ef19f1d39d3c55aa0ab53f3c9`.
- Earlier M2 engineering QA, rejected detector trial and archived ResNet comparison remain preserved at their original paths and commits.
- Technical closure was recorded at `69fc285890b9e05a9f12e993aca0109ed4276192`; the enclosing commit records this repository handoff. See [navigation](../../README.md) and [source checks](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/VERIFICATION.md).

## Pre-holdout gate and frozen settings
- Clean manifest SHA256: `c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925`.
- Patient and image UID split isolation passed. Training summary links both original hashes to that manifest; classifier settings and detector args reference data_clean_v1.
- Split counts: training 2375 lesions/2039 images/1034 patients; validation405/355/183; holdout787/709/349.
- Official test-priority policy:31 overlapping patients/83 source-training rows were assigned to holdout before training; project holdout differs from unmodified official source counts.
- Saved original validation predictions reproduced calibrated pipeline F1 .6448598130841121 without rerunning inference.
- Config SHA256: `cc07701c7fdaa9e4b48646f26247c8ca5800e9d472f83f2585b90808988bcd01`.
- Standalone classifier threshold .44; original pipeline proposal floor .01, top10 boxes, rounded4 exported detector confidence >=.05, malignant threshold .36, maximum probability per mammogram.
- Archived pipeline uses full-resolution CLAHE mammograms, unrounded predicted boxes for crops,10% crop padding/min64px, black square padding,380px bilinear resize and ImageNet normalization. Saved-probability rounding remains historical4 decimals.
- Detector:1024px, NMS IoU.7, max_det300, FP32. AP proposal floor .001; fixed operating-point P/R use confidence.05 and one-to-one greedy matching at IoU.5.
- Frozen source module hashes, checkpoint hashes, signed-off execution attestation and evaluator hash saved before heldout image access. SHA256 integrity attestation is not a personal digital signature.
- Output labels/summary consistently use pipeline threshold .36; crop threshold .44 remains separate.
- Cached rounded-box comparison crops are not used in final inference. Prepared detector JPEG and original-resolution pipeline results remain distinct protocols.
- No critical leakage/evaluation blocker found in reviewed evidence.

## Final heldout results
All settings frozen before the single run; no ResNet holdout evaluation.

| Component / unit | Precision | Recall | F1 | ROC AUC | Accuracy |
|---|---:|---:|---:|---:|---:|
| Detector lesions; fixed conf.05/IoU.5 | .135449735 | .487928844 | .212037548 | N/A | N/A |
| Classifier;787 annotated crops; threshold.44 | .583524027 | .817307692 | .680907877 | .805944669 | .696315121 |
| Full pipeline;709 mammograms; threshold.36 | .505133470 | .831081081 | .628352490 | .696583993 | .589562764 |

- Detector mAP50 **.272214035**; mAP50–95 **.113069734**. TP384/FP2451/FN403. TN/ROC-AUC undefined for this detection task; native optimized P/R are curve diagnostics only, never a selected test operating point.
- Detector subtype recall: calcification113/382=.295811518; mass271/405=.669135802.
- Classifier confusion TN/FP/FN/TP: **293/182/57/255**; average precision .731986716.
- Pipeline confusion TN/FP/FN/TP: **172/241/50/246**; average precision .659789706.
-108 mammograms had no retained detections;27 were malignant. No detection is not absence of cancer.
-147 of241 pipeline FP images had no malignant prediction overlapping an annotated lesion at IoU.5; annotation-matching screen, not proof of healthy tissue or causal error attribution.
- Classifier evaluation wall14.887s; full original-mammogram pipeline374.135s; free Tesla T4. These timings exclude earlier package/setup/restoration work.

## Verified artifact integrity
- Evaluator process exit0; one exclusive HOLDOUT_EXECUTION_CLAIM.json, created before heldout image/crop access.
-709 prediction JSON;787 crop predictions;12 annotated examples; detector/classifier/pipeline confusion plots, ROC/PR where applicable, curve coordinates, error records, source and environment saved.
- Independently recomputed six classifier/pipeline metrics and confusion matrices from saved predictions; all matched. Crop UID/class counts matched the clean manifest. All709 JSON labels/scores matched frozen settings;12 JPEGs passed image decoding verification.
-1472 artifact hashes verified.
- Artifact-manifest SHA256: `63748482e83838e62e90f33f9b1f43706ffb10fd73255dc7d7b775eabf71b50d`.
- Original detector unchanged: `108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5`.
- Original classifier unchanged: `7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa`.
- ResNet comparison preserved:best `43c0be1f74435f1d0db016b65db102d491e7500feaf7156cfae67caa56fa1fc7`;last `87c28f88f659c4cce1beaebecadfbdfed023c4333f375762519a5950f6d5049f`.
- Startup import failed before holdout access; installed the same pinned ultralytics8.4.203 baseline package and preserved startup log. No model or dataset changes.

## Artifacts
Drive root: `/content/drive/MyDrive/Ankh_Grad_Project`.
Closure: `evaluation/m3_final_technical_closure_v1/`.
- [Complete closure folder](https://drive.google.com/drive/folders/1M22wmbsnLWFoZ4YGO-7cAEjMIwyki4-C)
- [Final technical results](https://drive.google.com/file/d/1RMUtc6JLcYfwT6tepJkKZpKEbz4I4dnk/view?usp=drivesdk)
- [Frozen configuration](https://drive.google.com/file/d/1iFqlHtrgjD2xf3jTNpr6LNf9dC050S8R/view?usp=drivesdk)
- [Machine-readable results](https://drive.google.com/file/d/1_hR8NGw6Uwr_mYbcYxRh3iSolI5rHs3T/view?usp=drivesdk)
- [Annotated examples](https://drive.google.com/drive/folders/1fNn2dZketpBLkNtO7Mf2rt4YYz2XCMfp)
- [Execution notebook](https://colab.research.google.com/drive/1wkQMR3ukyVBwBauTpXqcqb8zSaFkQJh2)
Key evidence: PRE_HOLDOUT_SIGNOFF.json,HOLDOUT_EXECUTION_CLAIM.json,CLOSURE_VERIFIED.json,artifact_integrity.json,final_results.json,FINAL_TECHNICAL_RESULTS.md,source/final_heldout_evaluate.py,source/verify_closure.py,execution.log.
Prior validation: `evaluation/m3_validation_20261114T021250Z/`.
Archived comparator: `classifier/resnet50_comparison_v1/`; original prepared ZIP/weights/paths unchanged.

## Interpretation and remaining documentation
Calcification misses, unmatched proposals and lesion-enriched sampling limit generalization. Image metrics are correlated within patients. This is an independent project holdout, not external-site or clinical validation.
Historical validation classifier F1 .726790451 vs holdout .680907877; pipeline calibrated validation F1 .644859813 vs holdout .628352490. Different samples; no test-driven retuning.
Future genomics remains an independent evidence channel; susceptibility variants are not proof of current cancer. No genomic implementation performed.

Last command: verify_closure.py recomputed saved metrics, checked labels/counts/images/config/model/source hashes and verified1472 artifact digests; outcome TECHNICAL_CLOSURE_VERIFIED.
Next exact action: **STOP computation. Prepare final research report and presentation only when separately requested, using these locked results and archived comparative evidence.**
Do not rerun holdout, retune or train automatically. Repository handoff was separately authorized and leaves model/evaluation settings and experiment artifacts unchanged. Academic report, presentation, speaker notes and supervisor acceptance remain pending.


## Repository handoff — 14 November 2026

Main and PR #9 ancestry were reconciled; no duplicate merge was needed. The handoff adds verified artifact navigation, an experiment register, source/dependency checks and current-status corrections. All 11 tests, syntax checks, nine safe imports, five CLI help checks and 12 notebook-cell compilation checks passed. Details and environment are in [VERIFICATION.md](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/VERIFICATION.md). No medical dataset, weights or holdout inference were accessed for these checks. Final academic report, presentation and speaker notes remain pending. The enclosing commit identifies this handoff.
