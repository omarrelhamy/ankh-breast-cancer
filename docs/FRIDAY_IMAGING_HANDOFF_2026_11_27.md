# Friday imaging handoff — 27 November 2026
Recorded 26 November. **Completed experiments: weighted-BCE B4 and full-image YOLO 1536 comparison. Both rejected. Targets remain unmet.** This report supersedes the earlier interim epoch-10 status. New KNN experiment and fresh raw-mask audit are not completed.

## Supervisor explanation
YOLO proposes regions; B4 classifies each proposed crop. We also evaluate B4 on pre-identified annotated crops to measure classification independently of detection. These are different tasks. Changing B4's loss reduced false alarms but missed more malignant crops. Increasing detector resolution found more calcifications but lost mass localization and created more false positives. Neither change passed the registered gates, so original weights and inference settings remain selected. We did not reopen the final holdout.

## Cohorts and protocol
Reused 2375 training crops / 1034 patients (1400 benign,975 malignant), and405 validation crops /183 disjoint patients (235 benign,170 malignant;208 mass,197 calc).
The corrected mammogram endpoint contains348 distinct images,405 unchanged lesion rows,183 patients;188 benign and160 malignant images. Seven same-patient equal-byte alias pairs were merged under the previously authorized rule; no lesion labels or boxes changed. Image truth is any malignant annotated lesion.
Previous execution verified every2780 development crop hash against strict saved lineage, all355 original validation aliases, checkpoint hashes and patient separation. These do not establish absence of every perceptual near-duplicate or prove every ROI mask correct.

Protocol: experiments/DUAL_ENDPOINT_PREREG_2026_11_25.md, committed before execution. Weighted BCE changes focal gamma2 to0 with alpha1400/2375; original architecture, augmentation,AdamW lr1e-4/decay1e-4,input380,batch16,seed42,workers2,AMP,first2 backbone-frozen epochs preserved. Fixed .44 epoch selection,max30,patience8. Interrupted during10; exact epoch9 optimizer/scheduler/scaler/RNG checkpoint resumed at10. Normal early stop16,best8,exit0. Reported485.72 seconds is post-resume segment only, not total training time.
YOLO uses original weights, full-image1024 versus1536, alternating arm order, warm-up and GPU synchronization; no tiling/training/confidence sweep. Both pipeline arms use original B4 because BCE failed crop gates. No rejected-classifier combinations were evaluated.

## Measured endpoint comparisons
All are development results. Confusion ordering is TN,FP,FN,TP.

| Endpoint / arm | F1 | Accuracy | AUC | Precision | Recall | Confusion |
|---|---:|---:|---:|---:|---:|---|
| Original B4,405 crops,.44 |.726790|.745679|.835019|.661836|.805882|165,70,33,137|
| Weighted-BCE B4,same405,.44 |.710059|.758025|.832966|.714286|.705882|187,48,50,120|
| Original1024 YOLO+B4,348 images,.36 |.645933|.574713|.711503|.523256|.843750|65,123,25,135|
|1536 YOLO+B4,same348,.36 |.631579|.517241|.680535|.486486|.900000|36,152,16,144|

Crop subgroup F1: original mass .764706,calc .682081; BCE mass .797872,calc .600000.
Crop malignant recall: mass .847826→.815217;calc .756410→.576923.
BCE corrected25 originally wrong crops but spoiled20 originally correct crops. Accuracy rose while malignant F1/recall fell.

Paired patient bootstrap:1000 replicates,seed42,183 clusters. BCE-minus-original crop F1 delta95%[-.05235143,.01936090]; baseline F1 CI[.66661721,.78589801],candidate[.64323590,.77174656]. Independent recomputation from recovered private probabilities reproduced metrics and interval; aggregate audit committed at d042ef3.
Pipeline delta95%[-.05315921,.02293908]; original F1 CI[.57517562,.71067094],1536[.57013575,.69602142]. These pipeline values were observed in completed runtime output on25 November; the full private prediction archive was not successfully exported, so independent archive replay remains incomplete.
Bootstrap intervals do not remove repeated-validation/model-selection bias. No new hidden/external validation is claimed.

BCE fails4/5 gates: F1 gain,positive paired interval,calcification non-deterioration,recall non-deterioration. AUC tolerance passes.
1536 fails4/7 pipeline gates: F1 gain,positive paired interval,no added image false positives,AUC tolerance. Detector gates also fail overall localization and unmatched-box burden. Only one qualifying pipeline comparison occurred,so95% interval governed promotion; no post-hoc rule changes.

## Separate detector results
Confidence-rounded4>=.05,top10,greedy one-to-one matching IoU.5; proposal recall is NOT mAP.

| Quantity |1024 control|1536|
|---|---:|---:|
|Localized lesions|165/405|151/405|
|Calcification recall|42/197=.213198|54/197=.274112|
|Mass recall|123/208=.591346|97/208=.466346|
|Unmatched proposals|1048|1703|
|Unmatched/image|3.011494|4.893678|
|Mean matched IoU|.677038|.652796|
|Mean full-pipeline seconds/image|.495295|.513558|
|P95 seconds/image|.812106|.764022|
|Peak allocated GPU bytes|230827520|332177920|

Latency measures the complete processing arm, not detector-only forward time. Incompletely annotated tissue can contribute unmatched proposals; do not equate every unmatched box with proven benign tissue.

## Root-cause evidence and limits
- Small calcifications: higher resolution recovered12 calcification matches but lost26 mass matches; a global resolution increase did not solve overall detection.
- Aggregation: maximum retained crop probability allows one false-positive region to make an image positive.1536 added29 image false positives while recovering9 image true positives.
- Crop distribution: annotated boxes and detector boxes differ. Identical CLAHE/padding/normalization does not guarantee identical tissue content. Training JPEG crops and direct pipeline crops also differ in encoding.
- Scaling: source reads grayscale8bit; CLAHEclip2/grid8; square padding380 resize preserves aspect ratio but reduces small-detail resolution. Whether source bit-depth conversion is a demonstrated defect requires raw-image and mask inspection; no correction is justified yet.
- ROI masks: historical preparation/80-mask QA exists, but this continuation has NOT completed a fresh original-mask-to-box audit. No new mask error is established and no dataset version was changed.
- Selection: fixed thresholds were preserved in these trials, but the cohort has been used repeatedly. Original historical threshold-grid selection differs from new fixed-threshold epoch selection. Treat causal/generalization claims cautiously.
- Original ResNet crop F1 .754717 remains the stronger single-model research reference; fixed ensemble .757835 remains rejected. Neither is EfficientNet-only success.

## Published-method check
Source: https://doi.org/10.1007/s44196-024-00409-8 (Sections3–4).
The paper combines original/HRAT-enhanced B4 features,SMVB fusion and20-iteration chaotic-crow selection; it is not simply an existing B4 head replaced by KNN. It states70:30 and10-fold evaluation,100 SGD epochs,lr.004,momentum.7226,batch32. Patient-group separation and augmentation-before/after-split safeguards are not established in the inspected description. Its binary F1 uses precision and sensitivity. CBIS-DDSM's best reported classifier is ensemble-subspace KNN: F1 96.43%,accuracy96.175%; INbreast's best is MKSVM. These are published results,not ANKH measurements.
Faithful reproduction is not established: exact folds,patient grouping and several enhancement/search implementation choices remain unresolved. A frozen-feature KNN would be an adaptation and must be named accordingly. No ANKH feature extraction,KNN fit or405-crop KNN score is claimed in this delivery. Current runtime/data recovery also remains incomplete.

## Selected weights and exact inference contract
Retain original YOLOv8s and original B4:
- Detector SHA256108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5; Drive file1er7jkR90NgNCNb4Iwg5E6JnPQRiJJZVs.
- B4 SHA2567290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa; Drive file1qBZO6rjuqfDOYh_r6zF47qlXQ1P6NP4S.
Rejected BCE best SHA256786f25f0d2d7280e662129f00995b6f3d9308e13971431e65451c33d0428cc9e;last170a940cf66bc3c1dba0b541c36ff77c8478321e61706ff38904f8230d4bc8b7. These were measured during execution; full new-checkpoint durable export is NOT verified.

Input8bit grayscale→CLAHEclip2/grid8→three channels. YOLO full-image1024,proposalconf.01,locked Ultralytics defaults,top10; retain rounded4 detection confidence>=.05. Use unrounded box for10% padding/min64/floor-lower/ceil-upper/clipping. B4:black square padding,bilinear380,ImageNet mean[.485,.456,.406]/std[.229,.224,.225],class order benign,malignant. Crop threshold.44; image threshold.36,max retained rounded4 probability,empty default0. Boxes exported1 decimal;probabilities4;schema1.0. Empty detection is not clinical reassurance.
Environment:Python3.11.17,Torch2.14.1+cu130,Torchvision.29.1+cu130,Ultralytics8.4.203,OpenCV5.0.0.93,T4.
Source base2e0cca4; B4 runner2658934,detector runner3695af4. Original manifest SHA c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925; corrected5f641d2cd7a73d25d15ab4aedd30653685fbc9db7cf12a5c9489723937b3fded.

## Durable evidence, checks and remaining blockers
Recovered and verified: private BCE metadata/predictions/history/log/tests ZIP https://drive.google.com/file/d/1tENlXWI93zFrsdebnjqru2aKocKZYY73 ; Git aggregate audit experiments/results/b4_weighted_bce_independent_audit_2026_11_25.json.
42 maintained vision tests passed70.43s in the25Nov runtime; new runner syntax and Git blob identity checks passed. Not rerun26Nov.
Runtime archive was263078097 bytes,SHA358dd81440c92863aa0597e4dd12377da8dcecf67e71060ee5674d46515fee83. Only partial transfer succeeded. Do not call this archive delivered. Workspace maintenance subsequently removed previous local files; private metadata and Git records survived. Colab currently reconnects to a GPU but old runtime artifacts have not been reverified.
No genuine predicted-box mammogram figure was newly delivered here. No fabricated substitute is provided. Full archive/checkpoint recovery,raw-mask audit,KNN experiment and the genuine mammogram demonstration remain incomplete. No nine-service Drive consent was retried or granted.

## Reproduction commands
Do NOT invoke these to restart a completed claim.
```bash
uv sync --locked --no-group cpu --group gpu --extra notebook
uv run --locked --no-group cpu --group gpu --extra notebook python -m pytest -q vision/tests
# Requires the exact scoped root layout and frozen private files:
.venv/bin/python scripts/b4_bce_scoped.py --root /content/ankh_scoped
# --resume only for an incomplete matching last.pt; this run completed.
.venv/bin/python scripts/detector1536_scoped.py --root /content/ankh_scoped
.venv/bin/python scripts/independent_crop_audit.py --root /path/to/recovered/bce_metadata
```
Source-base modules must match the archived bundle and source hashes. Keep PYTHONPATH pointed at that source and CUBLAS_WORKSPACE_CONFIG=:4096:8.

## Friday speaking sequence
1. Problem and two-stage system: YOLO locates,B4 scores.
2. Data: training/validation patients disjoint; explain405 crops versus348 mammograms.
3. Controls: fixed thresholds,registered changes,closed holdout.
4. BCE comparison: fewer false alarms but17 more missed malignant crops;reject.
5. Resolution comparison:12 more calcification matches,26 fewer mass matches,29 extra false-positive images;reject.
6. Selected result: B4crop F1 .726790;complete pipeline .645933;targets unmet.
7. Literature: sophisticated published feature pipeline is not an independently reproduced ANKH result.
8. Limits and deliverable status: repeated-development selection,unfinished mask/KNN/demo/archive recovery.
