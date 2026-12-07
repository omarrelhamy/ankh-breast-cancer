# ANKH Milestone 3 comparative research

Research prototype, not a clinically validated diagnostic device. This document records the completed **validation-only comparator study**; it is not an instruction to launch another trial. The selected original pipeline subsequently completed its single frozen holdout evaluation, recorded in [M3 results](../evidence/M3_RESULTS_AND_EVIDENCE.md). ResNet-50 was archived and was not evaluated on holdout. Genetic risk is not proof of current cancer.

[Executed comparative report](https://drive.google.com/file/d/1ttwC0musI1yBX7ba9bTqFB8Ar_NjO_J_/view?usp=drivesdk) · [Artifact navigation](../../README.md).

## Evidence and comparability

| Peer-reviewed study | CBIS-DDSM task / models | Published result | Implication for ANKH |
|---|---|---|---|
| Liao & Aagaard, Scientific Reports 2024 [1] | Mass ROI benign/malignant; pretrained ResNet-50 vs Xception | ResNet-50 448px: AUC .7421, F1 .6538, precision .6800, recall .6296, accuracy .6824; 224px: AUC .7269/F1 .6043 | Relevant binary comparator, but mass-only and random image 80/10/10 split; patient isolation is not established by that description. Different crops and resolution prevent a direct ranking. |
| Shen et al., Scientific Reports 2019 [2] | Patch initialization followed by whole-image classification; convolutional networks | Best single-model image AUC .88; four-model averaging .91 | Demonstrates whole-image transfer learning; image-level AUC and ensembles cannot be compared directly with ANKH's annotated-crop F1. |
| Agarwal et al., Journal of Medical Imaging 2019 [3] | Mass versus nonmass patches; VGG16/ResNet50/InceptionV3 | Pretrained ResNet50 accuracy83.69±.15%, AUC .92±.01; InceptionV3 accuracy84.16±.19%, AUC .93±.01 across five runs | Supports pretrained CNNs, but lesion presence is different from benign/malignant. Does not justify replacing the requested ResNet comparator. |
| Petrini et al., IEEE Access2022 [6] | EfficientNet-based two-view whole-image classification | AUC .9344 with5-foldCV versus .8483 with original dataset division | Supports retaining EfficientNet as a plausible baseline; protocol-dependent performance and two-view fusion differ from ANKH single-crop classification. |

These studies do not establish an attainable F1 floor for our patient-isolated mixed mass/calcification validation set. We do not infer clinical superiority from cross-paper numbers. The 0.80 validation F1 goal is aspirational; epoch and threshold selection on that same set are optimistic.

## Architecture decision

Keep original YOLOv8s for localization: it already provides trained boxes and a measured latency baseline; this is an engineering reuse choice, not evidence of best medical detector performance. Its single class means detection mAP does not measure malignancy discrimination. The completed five-epoch detector trial was rejected and is not repeated.

Keep EfficientNet-B4 as the established comparator: compound depth/width/resolution scaling [4] and existing saved weights make it a defensible baseline. Its ImageNet architecture paper does not prove mammography performance. Choose ResNet-50 as the one new primary comparison: residual connections support deep optimization [5], it appears in reproducible CBIS-DDSM comparisons [1,3], pretrained weights are available, and one T4 can smoke-test its resource budget. No evidence here strongly requires an alternative architecture. No multi-view model, ensemble or new dependency is introduced.

## Recorded bounded comparison protocol

The following methods describe the completed historical run. The single-trial authorization is exhausted; all epoch and threshold selection below used validation only.

Reuse the saved prepared2375 training and405 validation crops, identical patient assignment, padding to square,380px resize, ImageNet normalization, existing training augmentation, focal loss gamma2/alpha1400÷2375, batch16, AdamW lr1e-4/decay1e-4, seed42, dropout.4 and two frozen-backbone epochs. Use torchvision ImageNet1K V1 weights. One run only:20epoch cap, early-stop patience5, cosine schedule20. Historical B4 used a30epoch cap/patience8; this budget difference prevents a pure architecture-only causal conclusion.

Select epochs using validation F1 and the same .05–.95 step.01 threshold grid as the established trainer. Also report threshold.5 and apply the same grid to BOTH classifiers on the identical405 crops. Clearly label all selected results as in-sample validation selection. Do not use either final holdout or synthetic positives for tuning. Preserve original checkpoints and separate run artifacts; save a single-execution guard before fitting.

Compare precision, recall, F1, accuracy, AUC, confusion matrices, ROC/PR curves, parameter count, checkpoint bytes and synchronized GPU forward latency on identical batches, with warmup and preprocessing excluded. Wall-clock training includes validation/checkpoint I/O. Ground-truth crop accuracy is not detector-crop accuracy. Reuse original YOLO boxes to isolate classifier changes; identical full-mammogram-derived enhanced crops, padding and image aggregation. Freeze the selected classifier crop threshold before primary pipeline evaluation at detector confidence.05. Joint pipeline retuning is exploratory only. Keep B4 unless candidate crop F1 improves and fixed-protocol pipeline performance supports promotion; do not launch another trial.

## Metrics explained

Precision asks how many malignant alerts were correct. Recall asks how many malignant cases were found. F1 balances those two and depends on the chosen threshold. Accuracy counts all correct labels and can conceal class imbalance. AUC summarizes ranking across thresholds, not the quality of one operating point. Confusion matrix entries are TN(correct benign), FP(false alarm), FN(missed malignant) and TP(correct malignant). Detector mAP measures box localization and confidence ranking at defined overlap thresholds. Crop-level and mammogram-level metrics answer different questions.

## Limitations and future genomics

Digitized film and lesion-enriched retrospective data do not establish performance on contemporary screening populations. Multiple views/lesions per patient are correlated. Small validation subgroups and repeated model/threshold selection add uncertainty. Expert annotation review, external site validation, calibration and prospective clinical assessment remain future work. No detection must not be presented as absence of cancer.

Future genomics should be a separate provenance-aware variant interpretation channel with variant evidence, classification confidence and uncertainty. It must not treat germline susceptibility as a cancer diagnosis or infer patient-specific genotype from unrelated mammograms. Link modalities only through verified patient/sample identifiers and lawful paired data; unpaired or synthetic integration demonstrates software connectivity only. Clinicians would interpret imaging suspicion and independently established genomic evidence together; no genomic implementation or clinical decision automation is performed here.

## References

[1] Liao L, Aagaard EM. An open codebase for enhancing transparency in deep learning-based breast cancer diagnosis utilizing CBIS-DDSM data. Scientific Reports14,27318(2024). https://doi.org/10.1038/s41598-024-78648-0 (Table1 and methods).

[2] Shen L et al. Deep Learning to Improve Breast Cancer Detection on Screening Mammography. Scientific Reports9,12495(2019). https://doi.org/10.1038/s41598-019-48995-4 ; https://pubmed.ncbi.nlm.nih.gov/31467326/

[3] Agarwal R et al. Automatic mass detection in mammograms using deep convolutional neural networks. J Med Imaging6(3),031409(2019). https://doi.org/10.1117/1.JMI.6.3.031409 ; https://pmc.ncbi.nlm.nih.gov/articles/PMC6381602/ (Table2).

[4] Tan M, Le Q. EfficientNet: Rethinking Model Scaling for Convolutional Neural Networks. ICML2019,6105–6114. https://proceedings.mlr.press/v97/tan19a.html

[5] He K et al. Deep Residual Learning for Image Recognition. CVPR2016,770–778. https://doi.org/10.1109/CVPR.2016.90 ; https://openaccess.thecvf.com/content_cvpr_2016/papers/He_Deep_Residual_Learning_CVPR_2016_paper.pdf


[6] Petrini DGP et al. Breast Cancer Diagnosis in Two-View Mammography Using End-to-End Trained EfficientNet-Based Convolutional Network. IEEE Access10,77723–77731(2022). https://doi.org/10.1109/ACCESS.2022.3193250 ; author manuscript updated to published version: https://arxiv.org/abs/2110.01606
