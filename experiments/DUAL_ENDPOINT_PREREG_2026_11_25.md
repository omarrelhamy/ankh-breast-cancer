# Dual-endpoint imaging preregistration — 25 November 2026
Status: GPU T4 connected; Drive final consent blocked by automatic approval review. NO new training,detector inference or pipeline score. This record is committed BEFORE execution; original controls,all prior evidence and final holdout remain unchanged.

## Evidence inspected
Original B4 training2375crops:1400benign/975malignant; validation405crops/183patients,235benign/170malignant. Focal gamma2,alpha1400/2375. Baseline fixed.44 F1 .726790,precision .661836,recall .805882,accuracy .745679,AUC .835019,TN165 FP70 FN33 TP137.
Calc197:F1 .682081,precision .621053,recall .756410,AUC .798427,TN83 FP36 FN19 TP59. Mass208:F1 .764706,precision .696429,recall .847826,AUC .868253,TN82 FP34 FN14 TP78. Saved loss trajectories show falling train loss with worse later validation loss; consistent with overfitting,not proof of its cause. Larger weight decay already failed and must not repeat.
Historical355-UID original-proposal review at confidence.05/IoU.5:calc42/197 matched,mass123/208,1084unmatched boxes,1249total. At.01 calc66matched but2921unmatched. These are historical355UID cached-proposal observations,NOT the corrected348-image measured experiment and not AP. Incomplete annotations may contribute to unmatched boxes. Raising confidence alone sacrifices calc recall. Tiling worsened localization/FP burden and must not repeat.
Corrected348-image control pipeline:F1 .645933,accuracy .574713,AUC .711503,precision .523256,recall .843750,TN65 FP123 FN25 TP135. All endpoints must stay separate.
Recent crop geometry audit found no below64pixel crop or aspect>2 among ResNetFN. No demonstrated annotation/preparation defect justifies modifying labels or rebuilding data.

## A — ONE B4 loss-function experiment
Hypothesis: focal emphasis on difficult examples may overweight ambiguous/noisy lesion appearances and contribute to generalization errors. Test gamma2→0, yielding class-weighted binary cross entropy, while preserving alpha1400/2375. This hypothesis is not established by error counts; a controlled trial is required.
Original EfficientNet-B4,ImageNet1K_V1,dropout.4,input380; same saved CLAHE crops/pad10%/minimum64/JPEG95/square-pad/ImageNet normalization; same flips,rotation15,brightness/contrast.2. AdamW lr1e-4,decay1e-4; cosineTmax30,batch16,workers2,seed42,AMP,features+BN frozen first2 epochs. No resampling,contrast ablation,extra architecture,seed sweep or threshold search.
Same2375train/405validation,patient-isolated. Rehash original manifests/archive,crop lineage and checkpoints. Replay original B4 at.44 before training; reject drift >1e-4 probability or changed confusion. No holdout pixels.
One fresh run folder classifier/b4_weighted_bce_dual_20261125; preserve all originals. Fixed threshold.44 for primary epoch selection and paired evaluation; strict earliest best,patience8,max30epochs,max120training minutes at completed epoch boundaries. Historical grid selection differs and remains a limitation. Resume only matching saved optimizer/scheduler/scaler/RNG/data/source state; never restart completed claim.
Save best/last weights,logs,loss history,environment,full settings/hashes and private probabilities. Abort on drift,nonfinite loss,OOM,missingGPU. No fallback batch/learning-rate changes.
Report F1,accuracy,AUC,precision,recall,TNFPFNTP,mass/calc subgroups; paired patient bootstrap1000seed42 resampling183patient clusters. Gates: F1 gain>=.01,positive lower95%F1 delta,AUC drop<=.01,recall drop<=.02,no calc-F1 deterioration. Report .80 and .89 attainment independently,never infer success from AUC/accuracy.

## B — at most ONE detector-side experiment
Hypothesis: whole-image1024resampling limits small/calcification visibility. Test single full-image YOLO imgsz1536 vs1024 using SAME original detector weights,no tiling,no retraining. Neither crop-size audit nor cached detection counts prove the cause; test may increase FP/latency.
Keep CLAHEclip2/grid8,proposal conf.01,NMSlocked defaults,top10,retained rounded4conf>=.05,originalB4,.36image threshold,max score/rounding/schema1.0. Same corrected348mammograms/405lesions/183patients and exact original aliases/fingerprints. No confidence/NMS/threshold sweep. Original1024full-image inference is paired control.
Alternate arm order,warm each arm once,synchronizeGPU,save per-image seconds/peakmemory,proposal boxes/scores,greedy one-to-one IoU.5 localization,calc/mass recall and unmatched-box burden. No AP claim unless separately implementing full proper AP calculation; cached top10 proposal recall is not mAP.
Max90minutes after staging,complete pairs before stopping,partial result cannot promote; exact identity-bound resume permitted.
Detector gates:calc localization recall gain>=.05,overall localization recall not lower,unmatched/image increase<=10%,mean latency<=3x,peakmemoryfits. Also report mean matchedIoU and recall at.25/.5/.75 descriptively without selecting a setting.

## C — same348-image full-pipeline comparison
Evaluate original control and1536detector+originalB4 to isolate detector effect,independent of crop-training success.
If B4 passes A gates,also evaluate original1024detector+candidateB4 and1536+candidateB4 as the preregistered2x2 combinations; if fails,do not use rejectedB4. This is not a post-hoc threshold sweep. Keep detector andclassifier separate attribution. All combinations must be fully measured before selecting; report all.
Original pipeline control must reproduce F1 .645933/confusion65,123,25,135. Fixed image.36,any-malignant image truth,canonical348grouping. Preserve every lesion label.
Pipeline gates per candidate: F1 gain>=.01,positive paired-patient95%F1 delta,no added imageFP,recall decline<=.02,AUC decline<=.01,no calc-localization decline,meanlatency<=3x. For multiple preregistered pipeline comparisons report95%intervals descriptively and use Bonferroni-adjusted98.333%positive lower intervals for promotion (up to3comparisons). Report .70 milestone separately from gates. If no gates pass retain original pipeline even if one point score is higher.
Save accuracy,F1,AUC,precision,recall,confusion,subtype-associated image errors,lesion localization,paired patient uncertainty. Image subtype overlaps if both mass/calc present:do not add overlapping subgroup counts as independent cases.
No used-holdout inference,tuning,newgroundtruth or sample exclusion.

## Freeze and deliver
Retain original selected bytes until a COMPLETED candidate passes gates. All candidate weights stay in fresh private folders. Record checkpointSHA256,source/environment/manifest/config hashes,exact class order/input dimensions/preprocessing,thresholds,NMS/proposalcap,rounding,aggregation,archived predictions. Report targets unmet if measured; if not executed report blocked/unmeasured,not failure or unattainability.
Current original detector SHA108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5; B4 SHA7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa. Old ResNet/ensemble evidence does not satisfy the EfficientNet-only objective.

## Actual blocker, not a result
On25Nov ColabT4 connected. Final Google Drive for desktop Continue action was rejected by automatic approval review because nine-service OAuth scope was not established as authorized. Inspected visible access list:Drive file read/edit/create/delete;mobile client configuration;people/profiles/contacts;messages from Google services;Drive activity;Photos/videos/albums;Drive documents read/edit/create/delete;primary email;Google personal-info association. Did not accept or bypass it.
Existing Drive connector reads remain available; they do not mount Colab data. No new data/GPU experiment can be claimed from saved notebook output. User decision on this exact expanded permission scope is required before final consent. No checkpoint or baseline changed. This is an authorization block,not a model failure or proof targets unattainable.
