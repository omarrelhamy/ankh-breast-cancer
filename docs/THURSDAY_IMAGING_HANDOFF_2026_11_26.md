# ANKH — Thursday imaging handoff
Prepared 23 November 2026 for Thursday 26 November. **Final development selection completed 23 November: original YOLOv8s+B4 frozen; candidate rejected; >=80% target unmet.**

Authoritative completion evidence: [completed paired evaluation and freeze](../experiments/IMAGING_SELECTION_COMPLETED_2026_11_23.md). The run resumed at15, early-stopped at17, best epoch9. Fixed-.44 candidate F1 .726316/AUC .829262/accuracy74.32%; original .726790/.835019/74.57%. Patient-bootstrap delta interval[-.023341,.021104]. All42 tests passed in51.20s. Drive authorization is complete.

## What I can tell my supervisor

“We built a two-stage mammography research pipeline. YOLOv8s proposes suspicious regions, and EfficientNet-B4 classifies the cropped regions as benign or malignant. We split patients between training, validation and test so images from the same person do not cross those groups. Original B4 achieved validation crop F1 72.68% and AUC 0.8350. ResNet-50 reached historical crop F1 75.47%, but its matched complete-pipeline improvement was negligible. A tiled detector experiment reduced complete-pipeline F1, so we rejected it. The controlled B4 regularization experiment resumed from its saved checkpoint, early-stopped at epoch17, and failed the paired acceptance gates. We have not reached the 80% target and will not reuse the already-evaluated holdout to improve the score.”

## What each component does

**YOLO is the locator.** It looks at the mammogram and proposes rectangular boxes with detection confidence. It does not itself establish whether a lesion is malignant. A lesion it misses may never reach the classifier.

**The classifier is the crop assessor.** B4 receives a crop around a proposed region and produces a malignancy score. ResNet-50 is an alternative classifier we compared. Its task differs from finding lesions in an entire mammogram.

**The complete pipeline combines both.** Original image → contrast enhancement → boxes → padded crops → classifier scores → annotated image and schema1.0 JSON. The mammogram-level score uses the maximum retained crop score. An empty detection list means “no lesion detected,” not “no cancer.”

## How the data were prepared

CBIS-DDSM mammograms, lesion annotations and masks underpin the imaging work. The recorded prepared dataset contains 3,103 mammograms and 3,567 lesion instances. Patient-overlap correction was performed before the frozen evaluation. The manifest records image, patient, split, lesion label and geometry; its hash makes changes detectable. Eighty resized-mask cases were screened; one unusable mask was excluded.

The classifier uses 2,375 training crops from 1,034 patients: 1,400 benign and 975 malignant. Validation contains 405 crops from 183 separate patients: 235 benign and 170 malignant, comprising 197 calcification and 208 mass crops.

The original validation identifiers numbered355, but seven same-patient duplicate image-byte pairs meant348 unique mammograms. The approved corrected development cohort merges those aliases at image level while keeping all405 lesion labels and boxes. A benign lesion stays benign even when another lesion on the same image is malignant; only image-level truth uses “any malignant lesion.”

Images are read in grayscale and enhanced with CLAHE. Boxes receive10% context, minimum64-pixel crop dimensions, square black padding and a380×380 classifier resize, followed by ImageNet normalization. Training augmentations include flips, rotation and brightness/contrast jitter. Validation transforms are deterministic. Saved preflight verified crop membership, labels, source lineage and byte identity, with no recorded cross-split exact-byte or identical-pixel duplicates. These checks do not prove absence of all perceptual near-duplicates.

## Which models trained, and what changed

| Model or experiment | Training / control | Decision |
| --- | --- | --- |
| Original YOLOv8s | Historical50-epoch detector training | Retained |
| YOLO fine-tuning candidate | Historical5-epoch trial | Rejected |
| Original EfficientNet-B4 | ImageNet transfer learning; best epoch9, early stop17 | Selected and frozen classifier |
| ResNet-50 comparator | Same2,375 train/405 validation crops; historical epoch budget differed | Better observed crop F1; insufficient matched pipeline gain |
| Tiled inference | Existing weights, fixed thresholds; no retraining | Completed and rejected |
| Regularized B4 | New controlled run; only AdamW decay .0001→.001 | Completed through early stop17; best9; rejected |

The regularized B4 recipe preserves learning rate .0001, cosine schedule, batch16, seed42, focal-loss gamma2 with automatic alpha, two frozen-backbone epochs, dropout .4, maximum30 epochs and early-stop patience8. It started from the same ImageNet initialization recipe, rather than extending original B4's best checkpoint. Resuming now must restore its existing optimizer, scheduler, AMP and random-number states, not begin a new run.

An **epoch** is one pass through the training set. **Early stopping** stops after repeated failure to improve validation selection performance. **Regularization** discourages excessive fitting to training examples. **Transfer learning** adapts a network initially trained on another image collection.

## Results to present separately

All development scores below are used for research selection; they are not independent clinical validation.

| Model / endpoint | Cohort and threshold | Accuracy | Malignant F1 | ROC AUC |
| --- | --- | ---: | ---: | ---: |
| Original B4 crops |405 annotated validation crops, .44 |74.57% |.726790 |.835019 |
| Candidate B4 stored epoch9 best |Same405 crops, selected threshold approximately .44 |74.32% |.726316 |.829262 |
| Historical ResNet-50 crops |Same405 validation crops, historical selected operating point |Not reverified |.754717 |.8573 |
| Original complete pipeline |348 corrected development mammograms, .36 |57.47% |.645933 |.711503 |
| Tiled complete pipeline |Same348 mammograms, .36 |47.13% |.632000 |.662733 |

Candidate numbers are now confirmed by the completed fresh fixed-threshold paired comparison. Original crop numbers were independently recomputed from saved baseline probabilities. Candidate accuracy is derived from its stored confusion counts. Corrected pipeline numbers come from completed paired GPU evaluation.

Keep historical cached-proposal pipeline results separate: B4 F1 .6302/AUC .7057 versus ResNet F1 .6313/AUC .6923 on355 UID records. These are not the corrected348-image protocol. ResNet's crop advantage did not establish a meaningful pipeline improvement or statistically certain superiority.

**Accuracy** is the fraction correct. **Precision** asks how many positive predictions are correct. **Recall** asks how many true malignant examples are found. **F1** balances precision and recall; it is not interchangeable with accuracy. **AUC** measures ranking across thresholds; AUC .835 does not mean83.5% accuracy.

## Why the experiments won or lost

Tiling increased malignant image sensitivity .84375→.98750, but image false positives rose123→182, AUC fell, retained calcification localization fell42/197→21/197, and mean measured inference time rose .514→1.276 seconds/image. Five of seven preregistered gates failed. The paired patient-bootstrap F1-difference95% interval was[-.049722,.024508], which includes zero. We rejected it on the full evidence, not sensitivity alone.

Original B4 crop errors were70 false positives and33 false negatives. Calcification crop F1 .682081 was lower than mass F1 .764706. Regularized training loss continued to fall while validation loss rose, consistent with overfitting, but that does not prove a unique cause or justify declaring an unfinished run a final failure.

Candidate promotion requires fixed-.44 F1 gain≥.01, AUC loss≤.01, no calcification-F1 deterioration and a positive lower bound for the1000-replicate paired patient-bootstrap F1 difference. Resample patients together because their multiple crops are correlated. These intervals do not remove bias from repeated validation selection. A crop win must then transfer to development full-pipeline evaluation before promotion.

## Already-used holdout: archived results only

The original pipeline's once-used project holdout contains349 patients,709 mammograms and787 annotated lesions. Archived B4 crop accuracy .6963, F1 .6809, AUC .8059; archived pipeline accuracy .5896, F1 .6284, AUC .6966. These are rounded historical results from [the frozen M3 record](M3_RESULTS_AND_EVIDENCE.md), not new execution. No candidate has a new holdout score. Do not rerun or tune on this cohort. This retrospective lesion-enriched project dataset does not establish screening safety.

## Weights, settings and reproducibility

Weights stay in private project storage, not GitHub. Relative paths are under Ankh_Grad_Project.

| Artifact | Relative path / SHA256 |
| --- | --- |
| Original detector |detector/yolov8s_baseline_v1/weights/best.pt — 108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5 |
| Original B4 |classifier/efficientnet_b4_baseline_v1/best.pt — 7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa |
| Candidate best |evaluation/imaging_sprint_20261122_v1/classifier/training/best.pt — fb78cc22fb5e0a8c6decf0dde8f0ed280e413625df621850a63d3de99b361371 |
| Candidate resume state |evaluation/imaging_sprint_20261122_v1/classifier/training/last.pt — dbd0705ea5c68399eca4763bc0f6256d13d2e24bcc3d846e050b3be75b4eb6b2 |

Execution revision2e0cca40d80511967f34c1a006ce07aa398cb3e5; classifier config SHA256 d2044c4f5ee640c8c42a0c014349bbfbe974a7bca6c2222db936d04b0fcf5aca. Saved environment Python3.11.17, Torch2.14.1+cu130, torchvision0.29.1+cu130, TeslaT4. Original manifest SHA256 c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925; corrected manifest SHA2565f641d2cd7a73d25d15ab4aedd30653685fbc9db7cf12a5c9489723937b3fded.

The exact inference contract, provenance, error counts and machine-readable audit are in [the recovery evidence](../experiments/IMAGING_RECOVERY_2026_11_23.md). Generic CLI defaults do not reproduce the measured .36 mammogram operating point; use the recorded contract.

## Final delivery status and what remains

Completed: explicit Drive authorization, exact checkpoint/runtime identity verification, same-claim resume at15, normal early stop17, fresh paired fixed-.44 evaluation, patient-bootstrap gates, saved error review and model freeze. No extra experiment was selected. Original YOLO+B4 is retained; the80%/85% aspiration is unmet.

Candidate last.pt now hashes to e81b72674dfb18c0fd695c253646983f6c2680d81e4e7f4163fb40328174fe78 (epoch17); the epoch14 hash above is historical recovery provenance. Best checkpoint is unchanged. The private selection-freeze JSON hash is f96b4e5dd9e6f317f2edf3fb3062066f1ef36bc0ff8ecbedcd8ceb5b992ea8ff.

Remaining: supervisor acceptance, discussion of the unmet target and a separately justified future detector experiment/new independent evaluation cohort. The already-used holdout stays closed. The project is a research prototype, not clinical validation. See the [completed report](../experiments/IMAGING_SELECTION_COMPLETED_2026_11_23.md) for exact metrics, evidence and inference contract.
