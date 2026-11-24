# ResNet-50 contrast-preserving development trial — preregistration
Date: 2026-11-24. Status: registered before candidate training; no candidate result exists.
Scope: ONE new development-only run for PR #21 / Issue #15. No holdout inference, tuning, extraction or metrics.

## Evidence and hypothesis
The archived ResNet-50 probabilities reproduce F1 0.7547169811, accuracy 0.7753086420, AUC 0.8572966208 at the previously selected threshold 0.48 on 405 crops from 183 patients (170 malignant,235 benign). TN174 FP61 FN30 TP140. Mass F1 0.7549019608 (FP35 FN15), calcification F1 0.7544910180 (FP26 FN15). This is saved-prediction replay, not fresh inference.
Both subgroups fail similarly. The existing transforms perturb brightness and contrast after CLAHE. Hypothesis: removing only ColorJitter may preserve useful grayscale lesion contrast. This is a bounded plausible ablation, not evidence that augmentation caused the errors or a promise of 0.80. Probability errors alone cannot establish visual failure mechanisms; visual error review remains required.

## Frozen inputs and prerequisite checks
Reuse all 2375 training crops (1400 benign/975 malignant,1034 patients) and exactly405 validation crops (235 benign/170 malignant,183 patients). No split or image rebuilding. Match every crop byte SHA256 and label to the previously strict original-annotation provenance audit; reject missing/extra crops, label disagreement, changed patients, train/val patient overlap or byte overlap across patients. The earlier audit checked decoded-pixel duplicates and original crop geometry; this run revalidates its saved identity and all current crop bytes.
Original manifest SHA256 c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925.
Reference ResNet weights SHA256 43c0be1f74435f1d0db016b65db102d491e7500feaf7156cfae67caa56fa1fc7.
Reference predictions SHA256 614ff478d5ad9c3e041b92dc51de2be0a7833fe2d9b4089ab3470043a523e7ca.
Before training reproduce reference inference using original archived cls_utils eval transform. Abort if any crop probability differs >1e-4 or F1/confusion changes. Require live authorized Drive mount and CUDA GPU; never CPU-train as fallback.

## Candidate settings
ResNet50 ImageNet1K V1 initialization, same wrapper as historical model: features children except FC, flatten, Dropout(0.4), Linear(2048,1). Start this ONE new run from pretrained initialization, preserving original run/checkpoints; this is not resuming or overwriting a completed model.
Unchanged prepared CLAHE grayscale RGB crops,10% lesion padding,JPEG quality95; black square pad→380x380 resize, flips H/V p.5, rotation±15°, ToTensor, ImageNet mean/std. Remove brightness/contrast ColorJitter(0.2,0.2); keep evaluation unchanged.
Seed42; batch16; workers2; AdamW lr1e-4 decay1e-4; focal gamma2 alpha1400/2375; cosine schedule T_max20; AMP GPU; features and feature BN frozen first2 epochs; maximum20 epochs; early-stop5 non-improving epochs.
Primary selection: highest validation malignant F1 at FIXED0.48; strict improvement, earliest tie. This deliberate fixed-threshold selection differs from historical grid-selected checkpoints and prevents a new threshold search. Historical comparison remains development-selection biased, not a clean causal augmentation estimate.
Save best.pt,last.pt,optimizer/scheduler/scaler/RNG,per-epoch logs,environment,data/source hashes and atomic status to a fresh unique Drive folder. Resume only exact same candidate state/settings if interrupted; never restart or launch another seed. Abort for nonfinite loss, identity drift or unavailable GPU. Wall budget90minutes training; check only at complete epoch boundary. A timeout is incomplete and cannot promote.

## Evaluation and promotion
One final candidate inference on the frozen405; compare to fresh reference on identical bytes at0.48. Report malignant F1,accuracy,AUC,precision,recall,TN/FP/FN/TP and mass/calc subgroups. Paired patient bootstrap1000 replicates seed42, resample183 patients with replacement and retain all their crops; report percentile95% interval of candidate-reference F1 and absolute metrics. It does not remove validation selection bias.
All promotion gates required: completed training; F1>=0.80; paired F1 delta95% lower bound>0; AUC drop<=0.01; recall drop<=0.02; each mass/calc subgroup F1 drop<=0.02. No gate or threshold revision after results. If any fail retain original deployment YOLO+B4 and retain ResNet as best observed historical crop model.
Only after all crop gates pass evaluate original YOLO (unchanged weights/settings), corrected348-mammogram405-lesion183-patient development cohort, fixed pipeline threshold0.36, original proposal/preprocessing/max aggregation. Pipeline promotion additionally requires paired F1 gain>=0.01 vs0.645933014354067, patient-bootstrap lower bound>0, recall drop<=0.02 and no additional FP. Crop success alone never replaces deployed full pipeline.
All results remain development validation; independent final holdout has been used and stays closed.
