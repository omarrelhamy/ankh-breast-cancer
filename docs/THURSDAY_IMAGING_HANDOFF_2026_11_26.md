# ANKH — Thursday imaging handoff

**Latest last-sprint outcome:** fixed ensemble F1 **.757835**, below.80; promotion rejected. Original selections unchanged. This update supersedes earlier best-observed/scope statements below. [Completed last-sprint evidence](../experiments/LAST_IMAGING_SPRINT_2026_11_24.md).
Updated24 November2026 for Thursday26 November. **The authorized GPU work is complete. The0.80 crop-F1 goal remains unmet.** Original ResNet-50 is the strongest verified crop reference; original YOLOv8s+B4 remains the complete-pipeline selection.

## What to tell Dr Hisham and Paula
“We built a two-stage research system: YOLO finds suspicious regions, and a classifier scores each crop as benign or malignant. We verified patient separation and reproduced the original ResNet-50 result on405 validation crops: F1 75.47%,accuracy77.53%,AUC0.8573. We then completed one preregistered augmentation trial using the same data and a fixed threshold. It reached F1 73.03% and failed promotion gates, especially recall and calcification performance, so we rejected it. Our retained full mammogram pipeline remains YOLO+B4 with F1 64.59% on348 corrected development mammograms. We have not reached80%, and we did not reuse the already-evaluated holdout.”

## What each part does
**YOLO is the locator.** It proposes rectangular regions and detection-confidence scores. A cancer region it misses may never reach the classifier. Detection confidence is not a malignancy diagnosis.
**The classifier assesses a crop.** EfficientNet-B4 and ResNet-50 are alternative CNN architectures. Each returns a score for malignant versus benign tissue in the supplied region.
**The complete pipeline combines both.** Original mammogram→contrast enhancement→YOLO boxes→padded crops→classifier scores→annotated output and schema1.0 JSON. The image score is the maximum retained crop score. No detected lesion means “no lesion detected,” not “no cancer.”
A classifier evaluated with human-annotated lesion boxes receives better localization than a real detector can guarantee. This explains why crop and full-pipeline scores must be presented separately.

## How we prepared the data
We reused the existing CBIS-DDSM mammograms, lesion labels, boxes and masks; no dataset rebuild or new split occurred in this trial.
Training:2375 crops,1034 patients,1400 benign/975 malignant. Validation:405 crops,183 different patients,235 benign/170 malignant;208 masses and197 calcifications. Patients do not overlap between training and validation.
The original validation list had355 identifiers but only348 unique image files because seven same-patient alias pairs contained duplicate image bytes. The corrected mammogram cohort merges these aliases while preserving all405 lesion annotations. Mammogram truth is malignant if any annotated lesion is malignant; an individual benign crop keeps its benign label.
Preparation uses grayscale CLAHE contrast enhancement,10% box context and minimum64-pixel crop dimensions,then square black padding,380×380 resize and ImageNet normalization. Prepared crops are JPEG quality95. Validation transforms are deterministic.
A prior strict audit matched crops back to original annotation geometry and checked byte/pixel duplicates. This run anchored that audit by SHA256 and checked every current training/validation crop byte, label and membership. These checks do not rule out every perceptual near-duplicate or all dataset bias.

## What trained and what happened
Transfer learning means adapting an ImageNet-pretrained network. An epoch is one pass through training data. Focal loss weights difficult examples and the malignant class. Regularization discourages overfitting. Early stopping ends a run after a registered number of non-improving validation epochs.

| Model / trial | Training and stopping | Decision |
| --- | --- | --- |
| Original YOLOv8s | Historical50-epoch detector training | Retained detector |
| YOLO fine-tuning | Historical5-epoch trial | Rejected |
| Original B4 | ImageNet transfer learning; best9,stop17 | Retained complete-pipeline classifier |
| Original ResNet-50 | Budget20,patience5; best13,stop18 | Best verified annotated-crop reference |
| Regularized B4 | Only AdamW decay .0001→.001; exact saved run resumed at15,stop17,best9 | Rejected |
| Tiled detector inference | Same weights; no training | Rejected |
| New ResNet contrast trial | One seed/run; removed brightness/contrast jitter; best7,stop12 | Rejected |

The new trial preserved ResNet50,ImageNet1K V1 initialization,Dropout.4,380 input,AdamW lr.0001/decay.0001,cosine schedule20,batch16,seed42,workers2,focal gamma2/alpha1400/2375,and two frozen-backbone epochs. Flips and±15° rotation stayed. The hypothesis was that retaining CLAHE contrast could help; the measured result did not support promotion.
Its protocol was committed before execution. Every epoch used fixed threshold.48,max20epochs,patience5. Historical ResNet used a validation threshold grid; the new run did not. This difference and repeated validation selection limit causal conclusions about augmentation.

## Results: crop and mammogram endpoints
All scores below are development-validation results, not new hidden/external validation.

| Model / endpoint | Cohort; threshold | Accuracy | Malignant F1 | AUC |
| --- | --- | ---: | ---: | ---: |
| Original B4 crops |405 annotated crops;.44|74.57%|.726790|.835019|
| Regularized B4 crops |Same405;.44|74.32%|.726316|.829262|
| Original ResNet crops, freshly reproduced |Same405;.48|77.53%|.754717|.857297|
| New ResNet contrast trial |Same405;.48|76.30%|.730337|.848461|
| Original YOLO+B4 pipeline |348 corrected mammograms;.36|57.47%|.645933|.711503|
| Tiled pipeline |Same348;.36|47.13%|.632000|.662733|

Historical cached355-UID B4/ResNet pipeline F1 .6302/.6313 used a separate protocol. It showed negligible improvement and is not the corrected348-image result. A higher crop score alone cannot justify replacing the pipeline classifier.
Accuracy is the fraction correct. Precision asks how many positive predictions are truly malignant. Recall asks how many malignant examples are found. F1 balances precision and recall. AUC measures ranking across thresholds; AUC.8573 is not85.73% accuracy.

## Why the new trial lost
Original ResNet:61 false positives and30 false negatives. New trial:56 false positives and40 false negatives. It traded five fewer false alarms for ten additional missed malignant crops.
Overall precision .696517→.698925 barely changed; recall .823529→.764706 fell. Mass F1 .754902→.752577; calcification F1 .754491→.703704.
The paired patient-bootstrap F1-difference95% interval was[-.072714,+.021686],using1000 resamples,seed42. Patients are resampled together because their crops are correlated. The interval includes zero and does not establish reliable gain; it also does not prove a causal harmful effect of removing jitter.
Four of five registered gates failed:0.80 F1,positive F1-difference lower bound,recall decline<=.02,and subgroup F1 decline<=.02. Only the AUC-decline gate passed. Therefore no new full-pipeline run was allowed by the protocol.
The original ResNet's absolute F1 interval[.693747,.814259] does not mean it achieved0.80. Bootstrap intervals do not remove selection bias.

## Frozen weights and reproducible inference
Paths are relative to private Ankh_Grad_Project storage. Previous models and the rejected trial remain preserved.

| Model | Path | SHA256 |
| --- | --- | --- |
| Original ResNet crop reference |classifier/resnet50_comparison_v1/best.pt|43c0be1f74435f1d0db016b65db102d491e7500feaf7156cfae67caa56fa1fc7|
| Original detector |detector/yolov8s_baseline_v1/weights/best.pt|108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5|
| Original B4 |classifier/efficientnet_b4_baseline_v1/best.pt|7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa|
| Rejected new ResNet |classifier/resnet50_contrast_v1_20261124/best.pt|8ed787337104e89f607b761d823b9018d2297f46253906d5b34dc82657906d49|

Use the saved architecture,preprocessing,class order benign0/malignant1 and threshold:ResNet crop.48,B4 crop.44,corrected mammogram.36. Generic CLI defaults do not reproduce the measured pipeline. The exact YOLO settings,score rounding,proposal cap,crop preparation and schema contract are in [the detailed delivery report](../experiments/RESNET_MODEL_DELIVERY_2026_11_24.md).
The locked environment is Python3.11.17,Torch2.14.1+cu130,torchvision.29.1+cu130,TeslaT4. Fresh ResNet probabilities matched the original archive within4.77e-7.42 repository tests passed in117.27s.

## What is complete and what remains
Complete:original ResNet weight/source/prediction audit,fresh reference inference,all saved development crop-byte checks,one preregistered GPU trial,normal stopping,fixed-threshold paired metrics,subgroups,patient uncertainty,error review,checkpoint preservation and model selection.
No execution blocker remains for this trial. The scientific goal remains unmet. One seed and repeated use of development validation limit generalization claims. Detector localization and image-level false positives remain bottlenecks.
The final holdout was already used once and stays closed. No new model has an independent holdout result. DA Section04 gives >85% classifier accuracy/F1 as an example on hidden validation; our development scores do not establish that acceptance example. Paula's acceptance of the existing baseline does not turn the0.89 aspiration into measured performance.
PR21 stays draft/unmerged; Issue15 stays open for the unmet objective. Dashboard and VCF work were not changed.

Evidence: [completed report](../experiments/RESNET_MODEL_DELIVERY_2026_11_24.md) · [preregistered protocol](../experiments/RESNET_CONTRAST_PREREG_2026_11_24.md) · [exact metrics](../experiments/results/resnet_contrast_comparison_2026_11_24.json) · [all-metric uncertainty](../experiments/results/resnet_contrast_uncertainty_2026_11_24.json) · [machine-readable freeze](../experiments/results/imaging_model_freeze_2026_11_24.json) · [private run,logs and weights](https://drive.google.com/drive/folders/1JlPhwIUOL9MI9RSAlIw4X8xtL3OOtDed).

## Last controlled imaging sprint — 24 November continuation

Last controlled sprint completed on T4: fixed equal-mean B4+ResNet ensemble, preregistered at3ea3308 before scoring. No network retraining, learned combination weights or threshold search. Geometry audit verified405 validation JPEGs; no crops below64pixels and no aspect>2 among ResNet false negatives. Complementary original errors46 vs34 motivated combination.

Ensemble at fixed.48: F1 .7578347578,accuracy .7901234568,AUC .8672590738,precision .7348066298,recall .7823529412. ResNet .7547169811/.7753086420/.8572966208/.6965174129/.8235294118. Paired patient-bootstrap1000seed42 delta95%[-.0270146,.0346470]. Four of five gates fail; reject promotion. Ensemble has highest observed combination F1 but has NOT reached.80 and is NOT selected. Original ResNet remains retained single-model crop reference; original YOLO+B4 complete pipeline remains F1 .645933 on348 corrected mammograms. No pipeline rerun after failed crop gates. Holdout untouched; previous weights preserved.

Fresh baseline probability replay errors ResNet4.77e-7/B42.98e-7. Independently downloaded CSV reproduces all9 common-threshold model/subgroup metric rows,formula,hash and patient alignment; bootstrap independently replayed. Source syntax passed. Prior42-test result remains historical,not rerun in this inference-only sprint.

[Completed report](https://github.com/omarrelhamy/ankh-breast-cancer/blob/audit/imaging-sprint-2026-11-22/experiments/LAST_IMAGING_SPRINT_2026_11_24.md) · [aggregate audit,exact hashes and final selection](https://github.com/omarrelhamy/ankh-breast-cancer/blob/audit/imaging-sprint-2026-11-22/experiments/results/last_ensemble_audit_2026_11_24.json) · [private predictions/result](https://drive.google.com/drive/folders/1BRYDS_6OFZe9gbj8-gM7fe8bSTyxi1Ra). No execution blocker remains; unmet target and independent-validation limits remain. PR21 stays draft/unmerged; Issue15 stays open.

Student explanation: “We combined the already-trained models because they made different mistakes. Combining them required no new training. It slightly improved observed F1 but missed more cancers and weakened calcification performance, so we kept the original models. A crop score and a whole-mammogram score measure different tasks.”
