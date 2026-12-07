# Completed ResNet verification and one bounded improvement trial
24 November 2026 — PR #21 / Issue #15. **Execution complete; >=0.80 malignant crop F1 not achieved.**

## Selection
Retain **original ResNet-50 as the verified best observed annotated-crop research reference** (F1 0.7547169811320755), and **original YOLOv8s + original EfficientNet-B4 as the frozen complete mammogram pipeline** (corrected development F1 0.645933014354067). These are different endpoints. The new ResNet contrast trial is rejected; it cannot replace either selection. No new full-pipeline evaluation was run after failed crop gates. The previously used final holdout was neither extracted nor evaluated.

## Verified original ResNet
Independently downloaded/rehashed original weights, saved predictions, executed training source, settings and history. Archived history confirms best epoch13 and normal early stop18 (budget20/patience5). Historical selection used a .05:.01:.95 threshold grid, selecting approximately .48.
Fresh T4 inference on all405 existing validation crops reproduced F1,accuracy,AUC and confusion exactly, with maximum probability difference 4.76837158203125e-7 from the archived CSV (abort tolerance1e-4).
The 405 crop basenames, labels and lesion types match the prior strict provenance audit. Current byte hashes of all2375 training and405 validation crops and the prepared archive were verified before training. Train1034 and validation183 patients are disjoint; no cross-patient/cross-split duplicate bytes. The prior audit also checked original lesion geometry and decoded-pixel duplicates. This turn reused its hash-anchored lineage rather than reprocessing all raw development images.

## One registered trial, completed
Protocol committed at **8fc79d8cae9ed5a4b91571b7ad2b26e42e6b0a39**, before candidate execution: [preregistration](RESNET_CONTRAST_PREREG_2026_11_24.md). The single hypothesis was to preserve CLAHE lesion contrast by removing brightness/contrast ColorJitter. Existing focal weighting already addresses training-class imbalance; neither subgroup alone explained the original errors. This was a plausible bounded augmentation ablation, not a demonstrated cause or a promise of0.80.
Same ImageNet1K V1 ResNet50 wrapper,380 input,Dropout.4,AdamW lr1e-4/decay1e-4,focal gamma2/alpha1400/2375,cosineTmax20,seed42,batch16,workers2,AMP,features/feature-BN frozen first2 epochs. Kept flips and ±15° rotation. Exactly one seed/run, fresh separate output; previous checkpoints preserved.
Candidate selection used **fixed threshold .48**, earliest strict best F1, patience5,max20epochs. It completed normally at **epoch12**, best **epoch7**. No threshold sweep or protocol revision. Process exit0; training_complete true. The selection rule intentionally differs from historical grid selection, so this is not a clean causal estimate of removing jitter alone.

## Paired crop results
Same development cohort:405 annotated lesion crops,183 patients,235 benign/170 malignant;208 mass crops (92 malignant),197 calcification crops (78 malignant). All values use fixed.48.

| Subgroup / model | Accuracy | F1 | AUC | Precision | Recall | TN / FP / FN / TP |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| All: original ResNet |.775309|.754717|.857297|.696517|.823529|174 / 61 / 30 / 140|
| All: new trial |.762963|.730337|.848461|.698925|.764706|179 / 56 / 40 / 130|
| Mass: original |.759615|.754902|.851012|.687500|.836957|81 / 35 / 15 / 77|
| Mass: trial |.769231|.752577|.866754|.715686|.793478|87 / 29 / 19 / 73|
| Calcification: original |.791878|.754491|.861775|.707865|.807692|93 / 26 / 15 / 63|
| Calcification: trial |.756345|.703704|.826977|.678571|.730769|92 / 27 / 21 / 57|

Patient-cluster bootstrap1000,seed42,183 patients sampled with replacement, keeping all each sampled patient's crops. Original F1 interval[.693747,.814259]; candidate[.666667,.791165]. Paired candidate-minus-reference intervals:

| Metric | Point difference | 95% percentile interval |
| --- | ---: | --- |
| F1 |-.024380|[-.072714,.021686]|
| Accuracy |-.012346|[-.058827,.030232]|
| AUC |-.008836|[-.044862,.023641]|
| Precision |+.002407|[-.049682,.052343]|
| Recall |-.058824|[-.120495,0]|

Mass F1 difference interval[-.060876,.053858]; calcification[-.131855,.026843]. Intervals are descriptive development uncertainty; they do not remove repeated-validation/epoch/threshold-selection bias or establish a clinically validated effect.
Four of five preregistered gates fail: F1>=.80,positive paired-F1 lower bound,recall decline<=.02,and subgroup F1 decline<=.02. AUC decline<=.01 passes. Reject for failure to demonstrate the required improvement; do not claim statistically certain augmentation harm.

## Error evidence
Original errors:61FP across43 patients and30FN across23 patients (one patient in both groups). Mass FP35/FN15; calcification FP26/FN15.
New model resolves25 originalFP but creates20 newFP; recovers9 originalFN but creates19 newFN. Net:5 fewerFP,10 additionalFN. Reference-correct/candidate-wrong39 versus reference-wrong/candidate-correct34; both wrong57,both correct275.
Reviewed16 high-confidence original errors (four per mass/calc × FP/FN) in a private contact sheet. Examples show varied crop contrast, surrounding tissue and small-detail visibility; they do not establish pathology-specific causes or label errors. Selection of confident errors is illustrative, not a representative clinical review. Review did not change the preregistered trial.
Private image: [saved error montage](https://drive.google.com/file/d/1gY_QcNeKh9tDNiUDwM5fFB2u8rvmIHOL/view).

## Complete mammogram endpoint stays separate
Completed Nov23 corrected cohort:348 unique mammograms,405 lesions,183 patients; image truth is any malignant annotated lesion among same-patient aliases; fixed threshold.36. Original YOLO+B4 accuracy .574712643678161,F1 .645933014354067,AUC .711502659574468. Tiling F1 .632000 rejected. Historical cached355-UID B4/ResNet F1 .6302/.6313 is a separate protocol and must not be compared as though it were the corrected348-image result.
Crop superiority cannot repair missed detector proposals or max-aggregation false positives. No healthy-control screening specificity or hidden/external validation claim follows from these lesion-enriched cohorts.

## Exact identities and inference
Paths relative to Ankh_Grad_Project. Weights remain private.

| Artifact | SHA256 |
| --- | --- |
| Selected original ResNet best.pt |43c0be1f74435f1d0db016b65db102d491e7500feaf7156cfae67caa56fa1fc7|
| Original ResNet archived predictions |614ff478d5ad9c3e041b92dc51de2be0a7833fe2d9b4089ab3470043a523e7ca|
| Original executed ResNet training source |7c8369fba9da6832cd456fba24f2fc953d782c76d19a9b953a9ea806fa3bebf1|
| New best.pt,epoch7 |8ed787337104e89f607b761d823b9018d2297f46253906d5b34dc82657906d49|
| New last.pt,epoch12 |87a9c2fc67f1958996e6087529a97c733fcef44874dfc2b537a7cf60607d957c|
| Paired private CSV |56b9eb284e81d8366c669774e104db0f2966f56fb08d88f59b11e14b64d8e9b6|
| Original private comparison.json |f295cc9a7b0abd256623d71eebfe10b7c4bd8e1680e52d619c10663722dc03f0|
| Private freeze JSON |1e36ee248dfb23b7bff94394be8a39e4a4d8fdc5fe9203cf8d75b913ac6b7b85|
| Exact trial runner |3a3c67c48acea014a63b93c669ca5f2c125d77723b8b8ed03fd00ced7ebfbbe3|
| Strict crop-identity audit |445e713a7d70ffd8584405bb21e306aa1fe7a462cc46a33042e5cf89ec47e432|

Original ResNet path classifier/resnet50_comparison_v1/best.pt. Load Model(False) from [the committed runner](scripts/resnet_contrast_trial.py), load checkpoint['model'],model.eval(),float32 sigmoid logits,malignant if score>=.48. For a prepared crop:RGB conversion,center black square pad,380×380 bilinear resize,ToTensor,ImageNet mean[.485,.456,.406]/std[.229,.224,.225]. Do not apply CLAHE twice to prepared crops. For original image ROIs, use unchanged grayscale CLAHE clip2/grid8 and10% padding/min64 preparation.
Pipeline weights/settings remain the [exact recorded inference contract](IMAGING_RECOVERY_2026_11_23.md#provisional-reproducible-inference-contract): original YOLO/B4 hashes,full-image YOLO1024/conf.01,top10,exported confidence>=.05,max rounded4 score,threshold.36,schema1.0,no tiling. B4's annotated-crop threshold remains.44.
Runtime Python3.11.17,Torch2.14.1+cu130,torchvision.29.1+cu130,TeslaT4; original pipeline source2e0cca40d80511967f34c1a006ce07aa398cb3e5. Manifest/archive identities and complete freeze: [machine-readable selection](results/imaging_model_freeze_2026_11_24.json).

## Verification, handoff and limits
42 repository tests passed in117.27s in the restored locked GPU environment. New comparator checks passed: self-pair exactly zero interval; synthetic perfect candidate passes gates; inverted candidate fails all gates. These synthetic checks are not model performance. Fresh reference inference,all development crop-byte identities,completion/best-checkpoint consistency,and independently downloaded new best-weight SHA passed.
[Exact crop comparison](results/resnet_contrast_comparison_2026_11_24.json) · [all-metric/subgroup uncertainty and error transitions](results/resnet_contrast_uncertainty_2026_11_24.json) · [private complete run](https://drive.google.com/drive/folders/1JlPhwIUOL9MI9RSAlIw4X8xtL3OOtDed) · [student handoff](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/THURSDAY_IMAGING_HANDOFF_2026_11_26.md).
No execution blocker remains for this bounded trial. Scientific limitations remain:0.80/0.85 goal unmet,one seed,selection-biased development set,no new independent validation,and detector bottlenecks. DA Section04 gives >85% accuracy/F1 as an example on hidden validation; these results do not establish that acceptance example. No additional run is authorized by this completed one-trial protocol. Issue15 stays open for the unmet objective; PR21 remains draft/unmerged.
