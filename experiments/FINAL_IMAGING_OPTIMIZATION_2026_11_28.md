# Final imaging optimization — 28 November 2026

Continued PR #21 from `d47bdf838110d893485d9eba76fd567fdcd6ed3a`. Actual local CPU feature experiment and cache-only detector search completed. Neither target met. No CNN retraining, holdout scoring, checkpoint replacement or merge.

## Completed measurements and selection

| Endpoint | Original reference | New result | Decision |
|---|---:|---:|---|
| B4 annotated-crop F1, 405 development crops | 0.726790 | KNN/PCA 0.677215 | Reject |
| B4 crop AUC | 0.835019 | 0.821577 | Reject |
| B4 crop recall | 0.805882 | 0.629412 | Reject |
| Corrected pipeline F1, 348 mammograms | 0.645933 | Best cache setting 0.649038; grouped selection OOF 0.644231 | Retain original |
| Detector F1, cached conf .05 operating point | 0.203956 | Exploratory top5 0.228531 | No promotion: localization recall declines |
| Detector mAP50, historical 355-UID evaluation | 0.295645 | No new full mAP evaluation | Historical scope explicitly distinct |

Detector reference: 165 TP,1048 FP,240 FN; calc42/197, mass123/208. Exploratory top5:161 TP,843 FP,244 FN; calc39/197,mass122/208. All405 annotation boxes are within source W/H bounds. This is not a new pixel-mask alignment audit.

## Frozen-feature experiment actually executed

Original B4 SHA7290e789...1859fa retained as an eval-mode, gradient-disabled extractor. Restored exactly2375 train and405 development crops; verified all2780 byte hashes against the prior strict provenance identity. No test crop was extracted or decoded. Cached1792-dimensional global-pooled features once. No network retraining.

Five StratifiedGroupKFold training-patient folds, seed42; StandardScaler and PCA fit only within each fitting fold. Grid60: k3/5/7/11/15 × uniform/distance × Euclidean/cosine × no PCA/PCA64/PCA128. Neighbor distances reused. Selected entirely on training OOF F1, recall/AUC tie rules; development scored once at fixed .5. Selected PCA64/cosine/distance/k15: training-head CV F1 .756294, development .677215. MassF1 .779661; calcF1 .546763. The encoder was originally supervised on ALL training patients, so this grouped CV evaluates only head selection conditional on that encoder; it is not independent CV of the complete training pipeline. Historical development reuse also limits independent generalization claims.

Paired183-patient bootstrap,1000 replicates,seed42: KNN-minus-original B4 F1 95%[-.106950,.000586]. Improvement not established; substantial recall loss. Replaying the original linear head directly from cached features matches archived probabilities within6.38e-6. Reloaded KNN artifact reproduces cached probabilities exactly.

## Detector cache experiment actually executed

Downloaded existing355-alias YOLO1024/B4 prediction cache; verified exact validation UID coverage and identical predictions across aliases, mapped to the existing348-image corrected manifest without changing any lesion annotations or patient split. Original pipeline F1/AUC replay exactly. Evaluated72 settings: confidence .01/.05/.10/.20; additional NMS .3/.5/.7; top3/5/10; max/top2-mean. Threshold fixed .36. Best full-development exploratory choice .05/.7/top5/max gives .649038; five patient-grouped selection folds give OOF .644231. This reused development cohort is not an independent test. Zero new detector or crop inference calls for this search.

The cache is already post-NMS/top10. Additional suppression is measurable; recovering previously suppressed boxes, larger top-k, changing margins, or KNN predicted-crop rescoring requires appropriate raw pixels/features. No such unavailable comparison is claimed. No failed tiling,1536-resolution or weighted-BCE experiment was repeated.

## Segmentation and inference exports

The attached da1-breast-cancer-detection2 PDF specifies detection/segmentation/classification; Gradpr notes prioritize classification. Current user instruction explicitly requests segmentation. Existing code converts annotation masks into boxes; it does not learn segmentation. Archive audit:9795 members,3103 box-label files, ZERO masks. Added a small supervised PyTorch encoder/decoder, paired expert-mask/hash/dimension/patient guards, BCE+Dice training, Dice/IoU evaluation, and original-crop-coordinate mask inference. This component is UNTRAINED and segmentation acceptance remains incomplete; boxes are never presented as segmentation supervision.

`vision.knn_inference.B4KNN` and `build_knn_pipeline` provide a research-candidate adapter with unchanged schema_version1.0 output. The rejected KNN is not the deployed/frozen classifier. Original `MammogramPipeline.predict` remains the reusable retained inference interface. No Agent2 schema migration or genomic changes.

## Remaining blockers

- The requested da1-breast-cancer-detection(1).pdf feature-method paper is not attached. The available detection2 PDF is the project specification. Original/enhanced feature fusion was not reproduced: exact source method and verified original training crop pixels are unavailable here; prepared crops are already CLAHE-enhanced.
- Genuine pixel ROI masks are absent from the prepared archive. Segmentation training and fresh mask-coordinate audit remain blocked pending those source masks.
- Local CUDA unavailable. A Colab T4 connected, but external upload of the340MB patient-linked development package was rejected by automatic approval review for lacking explicit authorization of that sensitive payload/destination. No upload or permission bypass occurred. Frozen-feature extraction ran locally instead. Targeted calcification fine-tuning and new raw-pixel pipeline experiments were not run; explicit approval of that Colab transfer would be needed for that route. Previous denial of broad Drive-for-desktop consent was respected.

## Reproducibility and verification

47 vision tests passed in10.66s; compilation passed. Includes leakage/byte-duplicate guards, optimized neighbor-grid agreement with sklearn, NMS/classifier alignment, real-mask/test-split rejection and odd-size segmentation coordinates. Synthetic test inputs are software checks, not experimental evidence. CPU extraction uses the existing PyTorch2.15.0 environment; fresh baseline replay quantifies numerical drift.

Commands from repository root: `python -m vision.feature_knn --checkpoint B4.pt --root classifier --identity identity.json --out results --device cpu`; `python -m vision.cached_postprocess --cache pipeline.json --manifest manifest.csv --corrected corrected.csv --out cache_results.json`; `python -m scripts.final_feature_audit --results results --identity identity.json --baseline baseline_predictions.json --checkpoint B4.pt --out audit.json`.

Aggregate configurations,selection summaries,paired audit and original freeze are in `experiments/results/final_*_2026_11_28.json`. Full search grids,private embeddings,head artifact,metadata and predictions are preserved separately; no patient records,weights or images committed. PR21 remains draft/unmerged; Issue15 remains open. Both requested F1 targets remain unmet.
