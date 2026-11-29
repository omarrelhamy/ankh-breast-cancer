# ANKH — Project state

**Recorded:** 14 November 2026  
**Current milestone:** M3 imaging — technical evaluation completed; academic report/presentation and supervisor review pending.

## Verified imaging status

- **M1:** Computer vision and dataset-selection literature review prepared as a separate Sprint 1 report.
- **M2:** CBIS-DDSM prepared as 3,103 mammograms and 3,567 lesion instances. Patient split overlaps corrected, cleaned manifest hashed, 80 resized-mask cases screened (one unusable mask excluded).
- **M3:** Original YOLOv8s and EfficientNet-B4 trained and evaluated. ResNet-50 comparator trained and archived. One detector fine-tuning candidate rejected. Model checkpoints and evaluation settings frozen before one independent holdout run.
- **M4:** VCF/MAF interpretation, matched-data investigation, evidence integration and dashboard are not yet implemented.

## Frozen M3 test results

Holdout: 349 patients / 709 mammograms / 787 lesions.

| Component | Precision | Recall | F1 | AUC |
| --- | ---: | ---: | ---: | ---: |
| Detector at confidence 0.05 / IoU 0.5 | 0.1354 | 0.4879 | 0.2120 | N/A |
| Classifier, annotated crops at threshold 0.44 | 0.5835 | 0.8173 | 0.6809 | 0.8059 |
| Full mammogram pipeline at classifier threshold 0.36 | 0.5051 | 0.8311 | 0.6284 | 0.6966 |

Detector mAP@0.5: 0.2722. Historical validation classifier F1: 0.7268; historical calibrated validation pipeline F1: 0.6449. The aspirational classifier F1 values of 0.80/0.85 were not met; the formal acceptance criterion and evaluation unit still require supervisor confirmation.

**Key limitations:** missed calcifications, low fixed-threshold detector precision, unmatched boxes, and 27 malignant-labeled mammograms with no retained detection. This is a university research prototype, **not** a clinically validated screening device.

## Evidence and next submission work

- [Handoff navigation, Sprint 1 files and archived experiments](docs/README.md)
- [Repository checks](docs/VERIFICATION.md)
- [Complete M3 metrics, figures, configuration hashes and links](docs/M3_RESULTS_AND_EVIDENCE.md)
- [Verified technical execution record](docs/EXECUTION_STATE.md)
- [Comparative literature and methods](docs/M3_COMPARATIVE_RESEARCH.md)
- [Milestone register](docs/DELIVERABLES.md)
- [Academic roadmap / supervisor decisions](docs/ROADMAP.md)

**Next:** Write the Milestone 3 final academic report, create the presentation and defense notes, then obtain supervisor review. Do not rerun holdout, tune on test outcomes or restart training under this milestone. GitHub document updates are not a claim of supervisor acceptance.

**Genomic phase:** no verified patient linkage exists between current CBIS-DDSM images and proposed TCGA-BRCA variant records. The next phase must begin with accessible variant data, explicit evidence semantics and scope approval.

## Python / uv migration — 15 November 2026

Task 2 packages the existing imaging modules with `pyproject.toml`, a resolved
`uv.lock`, Python 3.11, installed preparation/training/inference/validation commands,
and optional TOML configuration. Existing source behavior, checkpoint identities,
split logic, thresholds and schema 1.0 are preserved. No retraining, checkpoint
replacement or final holdout execution took place. The original 11 tests passed
before migration; the expanded 14-test suite passed in a fresh locked Linux CPU
environment. Windows CI and Colab CUDA guidance are provided; local Windows/GPU
execution and comparisons with private saved predictions remain unverified.
See [verification record](experiments/PYTHON_UV_MIGRATION.md) and
[setup/learning handoff](docs/PYTHON_UV_GUIDE.md). The branch is prepared for review;
M3 model conclusions and the academic next steps above are unchanged.

## Task 3A / 3B preparation — 15 November 2026

New imaging development scope: inspected repository and saved Drive training,
validation, error, QA and comparative evidence. Saved B4 crop probabilities replayed
exactly to historical validation F1/AUC. Historical holdout aggregate metrics verified
as records only; no holdout image inference, retuning or retraining performed.

Selected first experiment: paired original full-image vs full-image-plus-tile inference
with fixed historical YOLO/B4 weights. Python modules, TOML, patient/hash guards,
resumable paired caches, metrics/uncertainty and synthetic tests prepared. **Not executed
on real artifacts or GPU; no improvement claimed.** PR #10 remains unmerged; work is
stacked on its inspected branch with passing Linux/Windows CI. See
[diagnosis/protocol](docs/TASK3A_DIAGNOSIS_AND_3B_PROTOCOL.md),
[learning/commands](docs/TASK3_LEARNING_HANDOFF.md) and
[actual verification](experiments/TASK3_VERIFICATION.md). No further experiment or
expensive execution starts automatically. Existing M3 historical records remain intact.

## Task 3D execution audit — 15 November 2026

Free Colab T4 and the locked GPU environment verified; 23 tests passed. Original
validation JPEGs staged and manifest/checkpoint hashes matched. Maintained preflight
failed closed: 355 validation UIDs map to 348 unique image-byte streams, including
7 duplicate pairs and 3 pairs with conflicting UID-level image truths. No genuine
paired inference occurred, no performance metrics exist, and Task 3D remains incomplete.
A separate development-only corrected-manifest proposal is saved but unexecuted.
Frozen manifest, holdout, weights and thresholds are unchanged. See
[actual execution evidence and blocker](experiments/TASK3D_EXECUTION.md).

## Task 3D authorized cohort amendment — 15 November 2026

The user authorized a348-image development cohort preserving405lesion rows and
183patients. Independently audited all seven saved same-patient duplicate pairs
against the frozen original annotations, including three conflicting image truths.
Any-malignant aggregation resolves image truth without changing lesion labels/boxes.
Regenerated manifest SHA256 exactly matches the proposed `5f641d2c...7b3fded` artifact;
original manifest preserved. New private version, pair audit and lineage saved in Drive.
Explicit corrected-v2 code retains original-v1 rejection and requires rehashing all355
aliases before canonical348-image inference.32CPUtests passed. Current Colab access
failed (browser tunnel error / HTTP403); current raw-byte/GPU preflight and inference
remain unexecuted, not passed. Zero corrected pairs; scientific status inconclusive.
See [amendment, checks and commands](docs/TASK3D_COHORT_AMENDMENT_V2.md).

## Task 4A classifier experiment preparation — 16 November 2026

Prepared one EfficientNet-B4 training change: AdamW weight decay1e-4→1e-3, with
original learning rate, initialization, augmentation, focal weighting, sampling,
seed,30epoch budget and8epoch patience preserved. Reuses the maintained trainer.
Added original-image/crop provenance and cross-split duplicate guards, fixed-.44
paired405crop comparison, subtype/calibration/uncertainty reporting, logs and strict
one-run/resume identity. Corrected348image grouping preserves405lesion labels and
183validation patients; metadata patient separation verified, genuine pixel/crop
preflight still unexecuted.42CPUtests passed; no real B4 training/new checkpoint or
candidate metric. No local NVIDIA/connected GPU executor; known Colab403 route was
not retried. See [protocol, commands and learning handoff](experiments/TASK4A_B4_WEIGHT_DECAY.md).

## Imaging sprint execution audit — 22 November 2026

Issue #15 audited against PRs #10–13 at `2e0cca40d80511967f34c1a006ce07aa398cb3e5`; all remain unmerged. Locked CPU setup passed; 42 tests passed in 19.65s and compilation passed. Current frozen/corrected manifests and fingerprints matched hashes; 2375 train / 405 validation lesions and zero cross-split patient overlap verified from metadata. Independently downloaded and rehashed original YOLO/B4 checkpoint bytes; both matched. Current raw-pixel/crop preflight remains unverified. Colab is signed in and the configured T4 runtime subsequently connected to a GPU backend after one reload/reconnect. Drive mount is blocked: automatic approval review rejected “Connect to Google Drive” because it grants notebook code broad read/modify access; explicit user approval of that scope is required. The permission dialog is pending; no bypass attempted. Local CUDA unavailable. Drive connector rejected 999049545-byte prepared archive with HTTP413 / 268435456-byte limit. No current baseline replay, paired inference, training or new F1; no holdout pixels read. Original YOLOv8s+B4 retained provisionally; 26 November selection/freeze incomplete. See [execution evidence](experiments/IMAGING_SPRINT_2026_11_22.md).

## Imaging recovery — 23 November 2026

Supersedes the 22 November blocked-before-execution status above. Tiled paired GPU validation **completed and rejected**: corrected348-mammogram original F1 .645933/AUC .711503 versus tiled .632000/.662733, five of seven gates failed. Strict classifier preflight and original baseline replay completed in the prior GPU run. Current saved-artifact audit independently recomputed baseline405-crop F1 .726790450928382/AUC .8350187734668335/accuracy .745679012345679.

Candidate B4 training is **interrupted at epoch14**, not early-stopped: last.pt has optimizer/scheduler/scaler/RNG state, bad5/patience8, next epoch15, max30. Best epoch9 stored F1 .7263157894736842/AUC .8292615769712139 is not a completed paired comparison. No training_complete.json/comparison.json in the observed folder. A new Colab GPU backend connected, but automatic approval review rejected Drive reconnection because notebook code gains broad read/modify scope; explicit approval is required. No new inference/training, additional experiment, or holdout access this turn.

Original YOLOv8s+B4 retained provisionally; **final selection/freeze remains incomplete**, >=80% not reached by verified evidence. Exact candidate hashes, saved error diagnosis, distinct crop/pipeline endpoints and provisional inference contract: [recovery audit](experiments/IMAGING_RECOVERY_2026_11_23.md). PR#21 and Issues#15/#23 remain open. No dashboard or genomic changes.

## Thursday delivery handoff — 23 November continuation

Added [student-friendly Thursday handoff](docs/THURSDAY_IMAGING_HANDOFF_2026_11_26.md): detector/classifier roles, preparation, training controls, separate crop/pipeline accuracy-F1-AUC, rejected comparisons, weight hashes and a supervisor explanation. Working deliverable only: improvement selection/freeze remains incomplete. Existing Colab notebook opened disconnected with saved mount-failed output; current Drive authorization has not been verified. No dataset access, resume, inference, additional experiment or holdout run occurred in this continuation. The previously rejected broad Drive read/modify grant still needs explicit approval before accepting it. Do not describe the saved epoch-14 trial as completed.

## Completed imaging selection — 23 November 2026

Supersedes the interrupted/authorization-blocked statuses above. User explicitly approved Drive read/modify access; mount and exact source/runtime/checkpoint identity verified. Same claim resumed at epoch15 and early-stopped at17, best9; process exit0. Completed fixed-.44 candidate crop F1 .7263157894736842/AUC .8292615769712139/accuracy .743209876543210 versus original .726790450928382/.8350187734668335/.745679012345679. Patient-bootstrap delta95%[-.023341267422589556,.021104061339975715]; two of four gates fail. Reject candidate; tiling remains rejected. Original YOLOv8s+B4 selected and frozen with exact weights/settings/private freeze artifact. No additional experiment selected; >=80% goal unmet. Corrected348-image original pipeline F1 .645933014354067/AUC .711502659574468/accuracy .574712643678161. Fresh42 GPU-environment tests passed in51.20s. No holdout access/rerun, dashboard or genomic work, merges or deployment. [Completed evidence](experiments/IMAGING_SELECTION_COMPLETED_2026_11_23.md) and [final student handoff](docs/THURSDAY_IMAGING_HANDOFF_2026_11_26.md).

## Completed ResNet delivery — 24 November 2026

Supersedes the earlier 'no additional experiment selected' status. Original ResNet-50 weights/predictions/source independently audited; all405 crop bytes/labels match strict provenance and patient isolation. Fresh T4 inference reproduces F1 .7547169811320755/accuracy .7753086419753087/AUC .85729662077597 at .48, maximum probability difference4.77e-7. Original best13/stop18 verified in history. ONE contrast-preserving augmentation trial preregistered at8fc79d8 before execution, fixed.48,max20/patience5. Completed exit0,normal stop12,best7. Candidate F1 .7303370786516854/accuracy .762962962962963/AUC .8484605757196496; paired patient-bootstrap F1 delta95%[-.0727137136613234,.02168586231392947]. Four of five gates fail; reject. No candidate pipeline run after failed crop gates. Original ResNet retained as best verified crop research reference; original YOLO+B4 retained/frozen as whole pipeline (corrected348-image F1 .645933). No >=.80 claim. All42 regression tests passed117.27s; original and new weights preserved; independent new best.pt download hash verified. No holdout rerun, dashboard/VCF changes, merge or deployment. Issue15 remains open for unmet target,Issue23's prior recovery remains completed. [Completed evidence](experiments/RESNET_MODEL_DELIVERY_2026_11_24.md) and [updated student handoff](docs/THURSDAY_IMAGING_HANDOFF_2026_11_26.md).

## Last controlled imaging sprint — 24 November continuation

Last controlled sprint completed on T4: fixed equal-mean B4+ResNet ensemble, preregistered at3ea3308 before scoring. No network retraining, learned combination weights or threshold search. Geometry audit verified405 validation JPEGs; no crops below64pixels and no aspect>2 among ResNet false negatives. Complementary original errors46 vs34 motivated combination.

Ensemble at fixed.48: F1 .7578347578,accuracy .7901234568,AUC .8672590738,precision .7348066298,recall .7823529412. ResNet .7547169811/.7753086420/.8572966208/.6965174129/.8235294118. Paired patient-bootstrap1000seed42 delta95%[-.0270146,.0346470]. Four of five gates fail; reject promotion. Ensemble has highest observed combination F1 but has NOT reached.80 and is NOT selected. Original ResNet remains retained single-model crop reference; original YOLO+B4 complete pipeline remains F1 .645933 on348 corrected mammograms. No pipeline rerun after failed crop gates. Holdout untouched; previous weights preserved.

Fresh baseline probability replay errors ResNet4.77e-7/B42.98e-7. Independently downloaded CSV reproduces all9 common-threshold model/subgroup metric rows,formula,hash and patient alignment; bootstrap independently replayed. Source syntax passed. Prior42-test result remains historical,not rerun in this inference-only sprint.

[Completed report](https://github.com/omarrelhamy/ankh-breast-cancer/blob/audit/imaging-sprint-2026-11-22/experiments/LAST_IMAGING_SPRINT_2026_11_24.md) · [aggregate audit,exact hashes and final selection](https://github.com/omarrelhamy/ankh-breast-cancer/blob/audit/imaging-sprint-2026-11-22/experiments/results/last_ensemble_audit_2026_11_24.json) · [private predictions/result](https://drive.google.com/drive/folders/1BRYDS_6OFZe9gbj8-gM7fe8bSTyxi1Ra). No execution blocker remains; unmet target and independent-validation limits remain. PR21 stays draft/unmerged; Issue15 stays open.

Student explanation: “We combined the already-trained models because they made different mistakes. Combining them required no new training. It slightly improved observed F1 but missed more cancers and weakened calcification performance, so we kept the original models. A crop score and a whole-mammogram score measure different tasks.”

## Dual-endpoint scope — 25 November 2026

New user scope requires EfficientNet crop improvement and independent detector/full-pipeline improvement. Existing ResNet/ensemble results are not EfficientNet-only success. Inspected B4 subtype confusion/loss behavior and saved YOLO proposal/localization counts. [Preregistered one B4 weighted-BCE trial and one full-image1536-vs1024 detector trial](experiments/DUAL_ENDPOINT_PREREG_2026_11_25.md),with fixed thresholds,paired patient gates and conditional2x2pipeline comparison. NOT EXECUTED. T4 connected,but final Google Drive for desktop consent was rejected by automatic approval review because9service scope includes contacts/profiles,Photos,service messages and other permissions beyond established project access. No bypass or grant; current Colab mount not verified. Existing connector reads do not resolve GPU-data mounting. Exact expanded-scope user decision needed. No new weights,metrics,promotion,holdout access,or baseline changes. PR21/Issue15 comments updated. B4cropF1 .726790 and corrected348pipelineF1 .645933 remain retained; .80/.70 goals remain unmet and new candidate performance unmeasured.


## Safe scoped GPU execution — 25 November continuation

Supersedes the broad-consent blocker: user expressly denied Google Drive for desktop nine-service consent. No retry or approval. Existing connected Drive transfers plus short-lived links to ANKH files unblocked Colab without a mount or permission changes. All2780 development crops verified against saved lineage, original B4 probabilities replayed before fitting, all355 original validation aliases and YOLO bytes verified. Weighted-BCE B4 trial executing at fixed.44; interrupted during10, exact last.pt9 resumed with full saved state, not restarted. Best observed completed F1 approximately.710 at8; incomplete trial cannot promote. Full-image1536 paired runner staged, waits for BCE completion before timing. Source commits2658934/3695af4. Holdout untouched. Checkpoint export and completed comparison still pending; do not claim final metrics or completion from this entry.


## Friday delivery evidence recovery — 26 November 2026

Supersedes interim epoch10 status: weighted-BCE B4 completed,normal stop16,best8,F1 .7100591715976331;reject4/5 gates. OriginalB4 .726790450928382 retained. Full-image1536 paired run completed348/348,exit0,F1 .631578947368421 versus original1024 .645933014354067;reject4/7 pipeline gates and2 detector gates. Calc localization42→54/197,mass123→97/208,unmatched1048→1703. No rejected-BCE pipeline combinations or holdout execution.42 vision tests passed70.43s in25Nov runtime.

BCE metadata/predictions/history independently recovered from Drive; Git aggregate audit verified. Full new-checkpoint/pipeline-cache export was incomplete before workspace pruning; cannot claim durable full archive. Runtime recovery,raw-mask audit,new KNN experiment and genuine predicted-box mammogram demonstration remain incomplete. Literature inspected: DOI10.1007/s44196-024-00409-8 is a multi-stage feature fusion/selection framework,not a reproduced ANKH score. No new protocol or threshold changes. [Friday results,hashes,controls,source commands,presentation notes and explicit blockers](docs/FRIDAY_IMAGING_HANDOFF_2026_11_27.md). PR21 remains draft and Issue15 open; targets unmet.


## Final feature optimization — 28 November 2026

Executed frozen B4 embeddings on exactly2375train/405development crops locally;60 standardized grouped-training KNN/PCA settings. Selected PCA64/cosine/distance/k15:development F1 .677215 vs originalB4 .726790;reject. Cached detector72-setting search:best exploratory348-imageF1 .649038;grouped selectionOOF .644231 vs original .645933;reject promotion. Original YOLO1024+B4 frozen settings preserved;ResNet crop reference unchanged.47tests pass; no holdout scoring or failed-experiment repeat. Lightweight supervised segmenter and schema1.0 KNN adapter implemented;segmenter remains untrained because prepared archive has zero pixel masks. Original/enhanced fusion and targeted calcification fine-tuning not executed:missing exact method/original training pixels/masks,local CUDA unavailable,and Colab data upload rejected by automatic approval review. Local CPU extraction avoided external transfer. See [completed results and remaining blockers](experiments/FINAL_IMAGING_OPTIMIZATION_2026_11_28.md).


## November 29 supervisor meeting evidence

Replayed 348 mammograms and 405 annotated crops. Completed grouped calibration, detector proposal filtering and fresh B4 margin comparisons on 48 fingerprinted originals. Zero margin raised pilot pipeline F1 from 0.6667 to 0.7097. The detector filter raised F1 to 0.2932 but retained only four calcification matches. No candidate promoted. Added schema 1.0 frozen inference and documented remaining training and mask blockers in [the meeting brief](experiments/IMAGING_MEETING_2026_11_29.md).


## Full-cohort and targeted training follow-up

Recovered exactly 348 fingerprinted development originals. Zero-margin full pipeline F1 .621810 versus baseline .645933. Patient-grouped original/CLAHE B4 fusion F1 .724638 versus frozen B4 .777070 on 165 matched crops. CPU YOLOv8s detection-head fine-tune completed on 40 training patients. Paired 48-image detector F1 .184332 versus .221106, with calcification hits unchanged at 6/32. All candidates rejected. See [follow-up evidence](experiments/IMAGING_FOLLOWUP_2026_11_29.md).


## November 29 detector resume and localized B4 adaptation

Recovered the optimizer and EMA and ran a second YOLOv8s head-only epoch. The 48-image native comparison shows original versus resumed detector F1 .2211/.1732, AP50 .1906/.1670 and pipeline F1 .6667/.6885. Calcification hits remain 6/32 and detector FP increased by 34. B4 adapted on 96 IoU-matched training crops scored .7282 versus .7268 on 405 annotation crops, with no native pipeline F1 gain. The existing archived ensemble scored .7578. Retained original detector/B4. See [continuation evidence](experiments/YOLO_RESUME_2026_11_29.md).

## November 29 architecture follow-up

Audited 2,375 training and 405 development boxes. The 348-image detector replay gave 42/197 calcification matches, 123/208 mass matches and 3.011 unmatched boxes per mammogram. Seventy development calcification boxes shrank below 32 pixels at 1024. Found one incomplete training image that remained after a source mask exclusion. New detector and global training inputs exclude it. The grouped global/local replay scored F1 .6667 versus the frozen .6459, with 10 fewer true positives and 33 fewer false positives. An exploratory additive rule recovered one zero-proposal malignant case and scored .6492 at the same false-positive count. No candidate was promoted. Verified crop lineage and P2 weight transfer. Staged GPU-only detector and B4 runners; Colab sign-in and native training inputs block execution. See [measured results and run entry points](experiments/IMAGING_ARCHITECTURE_2026_11_29.md).

## November 30 imaging performance update

Patient-grouped calibration ran on 405 crops and 348 mammograms. The crop blend scored F1 0.7533 and malignant recall 83.5%, versus 0.7578 and 78.2% for the fixed blend. The full pipeline trial scored 0.6427 versus 0.6459 and missed one additional malignant mammogram. The additive rescue rule recovered zero cases at its zero-added-FP calibration budget. Kept the frozen pipeline and recorded the higher-recall crop candidate separately. GPU runs remained blocked at Colab sign-in, with no local CUDA and no verified native training JPEG tree. No P2 or staged B4 metrics, new checkpoints, or hidden holdout use. See [supervisor results and reproduction](experiments/IMAGING_PERFORMANCE_2026_11_30.md).
