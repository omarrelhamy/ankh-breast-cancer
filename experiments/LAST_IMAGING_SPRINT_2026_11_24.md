# Last controlled imaging sprint — completed fixed ensemble
24 November2026. **No0.80 F1 success. No retraining. Frozen baseline unchanged.**
Latest authorized scope supersedes the previous report's statement that its one-trial scope was exhausted. This sprint completed one genuinely different experiment: equal averaging of the two preserved pretrained classifiers, with no learned weights, calibration or threshold search.

## What we inspected and learned
Read current PR21 state and prior completed experiments. B4 regularization,YOLO tiling and ResNet contrast augmentation remain rejected and were not repeated.
Rejoined original B4/ResNet predictions and strict crop/annotation lineage on exactly405 crops/183patients. Train2375/1034patients and validation405/183patients remain isolated. ResNet is correct on46 B4 errors; B4 correct on34 ResNet errors. Both models share17FN and40FP. By lesion type, sharedFN mass9/calc8; sharedFP mass21/calc19. This supports testing complementarity; it does not identify a unique biological cause.
Fresh Colab ZIP-header inspection checked every405 validation JPEG hash and native dimensions. No minimum dimension below64. Among ResNet FN, mass median398×400 and calc319×329; none has aspect>2. Median short side after380square fitting is332.5mass/321.41calc. Thus the observed FN do not support a claim of extreme shape suppression or tiny native crops as the main cause. CalcFP crops are larger on average than correct calc crops (median468×439 vs269×271), but this association is descriptive, not a demonstrated contrast or label defect.
Saved error examples and annotations indicate varied tissue/context/detail. No new label correction or crop-geometry change is justified. The audit does not prove absence of perceptual duplicate images, annotation uncertainty or subtle scale effects.

## Registered experiment and execution
[Protocol](LAST_ENSEMBLE_PREREG_2026_11_24.md) committed at3ea3308317207cc3c8f611fe11c19372ddfea7d2 BEFORE ensemble scoring; runner124fb5dbee012130345f8b49a7ab0e34720254aa.
score=(ResNet sigmoid+B4 sigmoid)/2; malignant if score>=.48. Original380preprocessing,CLAHE-prepared crops,black-square pad,ImageNet normalization,float32 evaluation. Both original architecture/checkpoint contracts remain unchanged. Equal weights and threshold fixed before evaluation; no retraining was necessary and no new network checkpoint exists.
Authorized Drive mount and liveTeslaT4 verified. Restored locked source2e0cca40d80511967f34c1a006ce07aa398cb3e5/env; verified archive and all2780 development crop bytes against the strict identity. Loaded original weights and reproduced original ResNet probabilities within4.77e-7 and B4 within2.98e-7. One pass per classifier, then the single fixed combination. Process exit0. No final holdout extraction,inference or tuning.
The initial connector could not download the999MB archive (268MB limit); mounted Colab resolved this. This was not a final execution blocker.

## Results, consistently evaluated
Same405 validation crops,170malignant/235benign,208mass/197calc. Common threshold.48:
| Subgroup / model at .48 | F1 | Accuracy | AUC | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| all / ResNet | 0.754717 | 0.775309 | 0.857297 | 0.696517 | 0.823529 |
| all / B4 | 0.702381 | 0.753086 | 0.835019 | 0.710843 | 0.694118 |
| all / ensemble | 0.757835 | 0.790123 | 0.867259 | 0.734807 | 0.782353 |
| mass / ResNet | 0.754902 | 0.759615 | 0.851012 | 0.687500 | 0.836957 |
| mass / B4 | 0.793478 | 0.817308 | 0.868253 | 0.793478 | 0.793478 |
| mass / ensemble | 0.783069 | 0.802885 | 0.879123 | 0.762887 | 0.804348 |
| calc / ResNet | 0.754491 | 0.791878 | 0.861775 | 0.707865 | 0.807692 |
| calc / B4 | 0.592105 | 0.685279 | 0.798427 | 0.608108 | 0.576923 |
| calc / ensemble | 0.728395 | 0.776650 | 0.855096 | 0.702381 | 0.756410 |

Historical B4 operating point.44 remains F1.726790/accuracy.745679/AUC.835019. Its lower common-.48 F1 is a different operating point, not changed weights or a new training result. Prior B4 regularization(.44) .726316,ResNet contrast(.48) .730337 remain separate failed controlled protocols.
The ensemble reaches the highest observed combination F1 **.7578347578347578**, not.80, and not a promoted model. It improves precision and accuracy but reduces recall relative to ResNet. TN187/FP48/FN37/TP133 vs ResNet174/61/30/140:13 fewer false alarms but7 additional missed malignant crops.
Paired errors:22 reference errors fixed,16 previously correct cases made wrong; resolves18FP/creates5FP,recovers4FN/creates11FN.

## Uncertainty and promotion
1000 paired patient-cluster bootstrap resamples,seed42,183patients,all crops retained within sampled clusters. F1 difference+.003118;95% interval[-.02701461483739198,.03464700531351973].
|Metric|Candidate-minus-ResNet95% interval|
|---|---|
|f1|-0.027015 to 0.034647|
|accuracy|-0.014126 to 0.043373|
|auc|-0.004590 to 0.027139|
|precision|0.003349 to 0.075081|
|recall|-0.085540 to 0.000000|
Full subtype and absolute intervals are in the [machine-readable audit](results/last_ensemble_audit_2026_11_24.json).
Four of five preregistered gates fail: F1>=.80,positiveF1 interval lower bound,recall decline<=.02,subtypeF1 decline<=.02. AUC-decline gate passes. CalcF1 falls.754491→.728395; massF1 improves.754902→.783069. Improvement is not uniform and the total F1 gain is not statistically established. Bootstrap does not remove historical validation-selection bias.

## Final selection and inference contract
**Reject ensemble promotion. Retain original ResNet as single-model crop research reference (.754717); retain original YOLO+B4 full pipeline (.645933).** Highest observed combination and retained selection are distinct. No candidate full-pipeline inference was run because crop gates failed.
Original complete pipeline remains the previously measured corrected348-mammogram/405-lesion/183-patient endpoint:accuracy.574713,F1.645933,AUC.711503,threshold.36. Historical355-UID scores and405-crop scores are not interchangeable.
Weights,exact preparation,detector1024/conf.01/top10/exportedconfidence>=.05,score rounding/max aggregation,threshold.36,schema1.0 and frozen manifests remain as in [the original freeze](results/imaging_model_freeze_2026_11_24.json). ResNet standalone threshold.48 and B4 standalone.44 remain unchanged.
ResNet SHA43c0be1f74435f1d0db016b65db102d491e7500feaf7156cfae67caa56fa1fc7.
B4 SHA7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa.
YOLO SHA108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5.
Rejected ensemble contract SHA/source8853b1a2783ac034369b7b180541ff35d598285f2790d5325c53bbd915c5f0db; protocol SHA2a1ac7a2e1c37b210f9a1243de6a196374fd26d5e3e0f319b13fd474fc2d2091; private predictions SHAd9c4e0ee85b14af6cc3e1257514400c1a3ab702c83828fd4589a008cafdda2ce.
[Private source,predictions,result and final selection](https://drive.google.com/drive/folders/1BRYDS_6OFZe9gbj8-gM7fe8bSTyxi1Ra). Prior checkpoints preserved; no new single-model weights or deployed ensemble.

## Verification and student explanation
Source compilation passed. Independently downloaded predictions reproduce all9 model/subgroup metric rows; labels,patient IDs and lesion types match strict provenance; mean formula and CSV hash verified; independent1000-patient-bootstrap replay agrees. The earlier42-test suite result remains historical; no fresh full-suite result is claimed for this standalone inference-only sprint.
Supervisor explanation: “We examined both models' mistakes and crop dimensions, then preregistered one fixed ensemble because they make different errors. Fresh GPU evaluation achieved F1 75.78%, slightly above ResNet75.47%, but recall and calcification performance fell and uncertainty did not establish an overall gain. We therefore kept the original selections. YOLO locates regions; the classifier scores crops. The complete pipeline still has F1 64.59%, which must be reported separately. No holdout was reused.”
No execution blocker remains. Scientific limits:target unmet,selection-biased development cohort,no new independent/external validation,remaining detection errors and label/context uncertainty. A new architecture is not demonstrated to solve these errors by this evidence. This completed sprint does not pretend a network was retrained. PR21 remains draft/unmerged; Issue15 remains open.
