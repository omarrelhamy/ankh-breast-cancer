# ANKH imaging selection — completed 23 November 2026

**Development selection is complete. Original YOLOv8s + original EfficientNet-B4 retained and frozen. Neither tested improvement was accepted; the >=80% crop-F1 objective was not achieved.** This is a defensible model-selection result, not delivery of an improved score.

## Actual execution

After explicit user approval, accepted the existing Colab Drive permission and Google reauthorization. Verified mounted project path and Tesla T4 (15360MiB, driver580.82.07). Restored exact source `2e0cca40d80511967f34c1a006ce07aa398cb3e5` and locked Python3.11.17/Torch2.14.1+cu130/torchvision0.29.1+cu130 environment. Checkpoint hashes, saved run identity, Python and GPU/CUDA/cuDNN runtime identity matched. Current process audit found no matching old training process.

Staged only2,375 training and405 validation crops. Strict source-image/crop reconstruction and identity audit passed through the maintained wrapper. Existing claim resumed with `--stage train --resume`: **epoch15**, without restarting. Epoch15 selected F1 .702247/AUC .821126; epoch16 .717949/.822478; epoch17 .703963/.817222. **Early stopping at17**, best checkpoint still epoch9. Training completion and paired evaluation finished, process exit0. Finishing training session217.561826 seconds; peak allocated GPU memory5,694,757,376 bytes. This excludes earlier training and current input-audit/setup time.

Fresh repository tests in the restored GPU environment: **42 passed in51.20s**. No model source changes. Final holdout was not accessed, tuned or rerun.

## Completed fixed-threshold paired classifier comparison

Both arms use identical405 annotated crops from183 validation patients; original lesion labels preserved (235 benign/170 malignant). Threshold .44 fixed for both. Candidate epoch selection follows the pre-existing validation selection rule. Baseline predictions were saved during the original run and their digest reverified; candidate inference was completed now. Same checkpoint-selected threshold is approximately .44 in both.

| Metric | Original B4 | Regularized B4 |
| --- | ---: | ---: |
| Accuracy |.745679012345679 |.743209876543210 |
| Malignant F1 |.726790450928382 |.7263157894736842 |
| ROC AUC |.8350187734668335 |.8292615769712139 |
| Precision |.6618357487922706 |.6571428571428571 |
| Recall |.8058823529411765 |.8117647058823529 |
| TN / FP / FN / TP |165 /70 /33 /137 |163 /72 /32 /138 |
| Calcification F1 (197 crops) |.6820809248554913 |.6820809248554913 |
| Calcification AUC |.7984270631329455 |.7982115923292393 |
| Mass F1 (208 crops) |.7647058823529411 |.7632850241545893 |
| Mass AUC |.8682533733133433 |.8567278860569715 |

Paired patient-cluster bootstrap:1,000 replicates, seed42,183 patients, fixed.44. Candidate-minus-original F1 difference -.0004746614546978;95% percentile interval **[-.023341267422589556,.021104061339975715]**. Selection bias from validation epoch/threshold choice is not removed by this interval.

Gates: minimum.01 F1 gain **failed**; AUC drop at most.01 passed; calcification F1 not worse passed; positive bootstrap lower bound **failed**. Decision: reject/inconclusive, **do not promote**.

## Full mammogram pipeline: separate endpoint

Completed prior paired GPU experiment used348 unique development mammograms,405 lesions,183 patients, canonicalizing355 source UID aliases. Fixed original weights and.36 mammogram threshold.

| Metric | Original full-image pipeline | Tiled pipeline |
| --- | ---: | ---: |
| Accuracy |.574712643678161 |.471264367816092 |
| F1 |.645933014354067 |.632000 |
| ROC AUC |.711502659574468 |.6627327127659575 |
| Precision |.5232558139534884 |.4647058823529412 |
| Recall |.84375 |.9875 |
| TN / FP / FN / TP |65 /123 /25 /135 |6 /182 /2 /158 |

Tiling rejected:5/7 gates fail; calcification localization42/197→21/197; unmatched proposals/image3.0115→9.5402. No candidate-B4 pipeline inference was performed because it failed the prerequisite crop gates. Do not present crop scores as complete-pipeline scores.

Historical ResNet crop F1 .754717/AUC .8573 remains the highest observed standalone crop result among these records, but its matched cached-proposal pipeline F1 .6313 versus B4 .6302 did not establish a meaningful pipeline gain. Those355-UID cached-proposal scores cannot be compared directly against the corrected348-image scores above. No new ResNet execution or accuracy claim.

## Errors and additional-experiment disposition

Fresh paired crop analysis:25 prediction disagreements;13 original-correct/candidate-wrong,12 original-wrong/candidate-correct. Candidate recovers one malignant crop in aggregate but adds two false positives. Calcification F1 is unchanged; mass ranking AUC declines. Training loss decreased while later validation loss remained worse than its early minimum, consistent with overfitting but not proof of a unique cause.

Saved pipeline error review contains62 new tiled image false positives,24 recovered true positives and24 calcification-localization losses (overlapping categories), with six annotated private development examples.

**No additional experiment selected or launched.** The completed regularization change is effectively neutral, and the tested detector tiling change worsened discrimination/localization. The dominant detection problem merits future controlled work, but no specific next intervention has been preregistered and authorized. A new detector/preprocessing/resolution experiment needs a separate bounded protocol, controls and approval. The deadline is not a reason to sweep settings or reopen the used holdout.

## Frozen weights, configuration and evidence

Private root: `/content/drive/MyDrive/Ankh_Grad_Project`.

| Artifact | Relative path | SHA256 |
| --- | --- | --- |
| Selected detector |detector/yolov8s_baseline_v1/weights/best.pt |108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5 |
| Selected classifier |classifier/efficientnet_b4_baseline_v1/best.pt |7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa |
| Rejected candidate best |evaluation/imaging_sprint_20261122_v1/classifier/training/best.pt |fb78cc22fb5e0a8c6decf0dde8f0ed280e413625df621850a63d3de99b361371 |
| Completed candidate last, epoch17 |evaluation/imaging_sprint_20261122_v1/classifier/training/last.pt |e81b72674dfb18c0fd695c253646983f6c2680d81e4e7f4163fb40328174fe78 |
| Paired comparison |evaluation/imaging_sprint_20261122_v1/classifier/comparison.json |6d5de469c16ef979efb35d3aee8e348c15943d50457f348a5c14bb46ac29028e |
| Candidate predictions |evaluation/imaging_sprint_20261122_v1/classifier/candidate_predictions.json |9697515b487a1812d27e76a5668cb3c733d0192ddee8b6382b794e0e3ced948b |
| Selection freeze |evaluation/imaging_sprint_20261122_v1/selected_model_freeze_20261123.json |f96b4e5dd9e6f317f2edf3fb3062066f1ef36bc0ff8ecbedcd8ceb5b992ea8ff |

Freeze JSON was written exclusively, read back and matched. It contains selected weights, code hashes, settings, cohorts, paired comparison, error changes and test evidence. Original model bytes were independently rehashed again in the mounted runtime.

Inference contract: original full-image detector, no tiles; uint8 grayscale/CLAHE clip2.0 grid8; YOLO imgsz1024 proposal confidence.01, top10 proposals; retain rounded4 confidence>=.05 for mammogram scoring. Crop10% context/min64, RGB, centered black square pad,380 bilinear resize/ImageNet normalization; benign0/malignant1 sigmoid. Crop threshold.44; maximum rounded4 retained-crop probability at mammogram threshold.36; empty detections are not a clinical negative. Preserve schema1.0 and exact locked source. Full source/config/manifest hashes remain in [recovery contract](IMAGING_RECOVERY_2026_11_23.md); it is now superseded only in interruption/authorization/selection status and completed-last checkpoint identity.

[Student Thursday handoff](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/THURSDAY_IMAGING_HANDOFF_2026_11_26.md) · [Private evidence](https://drive.google.com/drive/folders/1J5FQEOhSJDwWLA1acOgHuMykFBNwnpCS).

## Supervisor-ready conclusion

“YOLO locates candidate lesions and B4 classifies their crops. We completed a controlled stronger-regularization trial and rejected it because paired validation did not improve. Tiling was also rejected. We retained the original reproducible pipeline: validation crop F1 72.68%, accuracy74.57%, AUC.8350; corrected full-pipeline F1 64.59%, accuracy57.47%, AUC.7115. The80% target remains unmet. The used holdout remains closed; a future generalization claim needs a new justified patient-isolated evaluation.”
