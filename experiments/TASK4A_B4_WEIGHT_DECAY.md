# Task 4A — one EfficientNet-B4 regularization experiment

Prepared 2026-11-16. **No real EfficientNet training or candidate performance result.**
Branch `experiment/4a-b4-weight-decay`, stacked on PR#12 commit
`f2466abbf3472459a4907c7582629de711bfa226`. Latest main inspected at `ef97416`;
PRs10/11/12 remain unmerged. This work does not require merging them.

## Investigation and one scientific change

The [original training log](https://drive.google.com/file/d/1QKxgeVypeXP2sJ-9_Ba2QT5eUQ49HkCE/view)
records best validation at epoch9 (F1≈.7268/AUC≈.8350), then training loss decreased
from .0595 to .0513 by epoch17 while validation F1/AUC did not improve sustainably.
That is consistent with overfitting, but does not establish its cause. There is no
historical validation-loss curve; the maintained trainer now records validation
focal loss during the existing prediction pass, without another model pass or
DataLoader iteration changing random-number consumption.

[Saved probability replay](task3a_evidence.json) established baseline crop F1
.726790450928382, AUC .8350187734668335, TN165/FP70/FN33/TP137 at threshold .44.
Calcification crops are harder: n197, F1 .6821/AUC .7984, FP36/FN19, versus mass n208,
F1 .7647/AUC .8683, FP34/FN14. Limited detail, crop context, annotation quality,
selection noise and sample size remain alternative explanations. Regularization
will not restore detail destroyed by resizing or guarantee improvement on calcifications.

**Only training-factor change: AdamW weight decay `1e-4 → 1e-3`.** Stronger decoupled
weight shrinkage is a low-cost test of excessive fit to 2375 correlated training
crops by a large pretrained model. Its risk is underfitting or suppressing subtle
features. There is no claim that this particular value is optimal, or that F1≥.89
is attainable. Paula's exact publication remains unidentified and incomparable.

| Setting | Original / candidate |
| --- | --- |
| Model / initialization | Same EfficientNet-B4, ImageNet1K V1; same random head seed42. Start a fresh run, not from historical best.pt. |
| Changed factor | AdamW weight decay .0001 / .001, all parameter groups as before |
| Learning rate/schedule | Same1e-4, cosine schedule over30epochs |
| Budget / stopping | Same30epoch maximum, patience8, two frozen-backbone epochs; frozen backbone BN remains eval |
| Data / batching | Same2375original train crops;405annotated validation crops; batch16/workers2 |
| Loss / sampling | Same binary focal loss gamma2, alpha auto=1400/2375; ordinary shuffled sampling, no new balancing |
| Crop / transforms | Same CLAHE source, .10context/minimum64, square padding,380resize, ImageNet normalization, dropout.4 |
| Augmentation | Same horizontal/vertical flips, rotation±15°, brightness/contrast jitter.2 |
| Selection | Same validation-only threshold grid .05–.95 step.01; best selected F1 epoch; earliest wins ties |

The wrapper passes the unchanged training settings explicitly. The trainer's legacy
weight-decay default remains1e-4. Added auditing, logging and resource controls are
engineering safeguards, not additional model-treatment factors. One historical
control checkpoint versus one seed is not a replicated causal study: original
hardware/software/init bytes were not all independently archived. Fresh baseline
prediction replay is required before the new fitting call.

## Data, identities and corrected-cohort interpretation

The existing frozen manifest and approved348-image amendment were reused, not rebuilt.
Metadata confirms2375training lesions/1034patients (1400benign,975malignant),405validation
lesions/183patients (235benign,170malignant), and **zero training/validation patient
intersection**. The corrected grouping preserves all lesion fields and348unique
validation mammograms. See [authorized correction](../docs/methodology/COHORT_AMENDMENT_V2.md).

The classifier's unit is a **lesion crop**. Preserve all405crop labels. A benign mass
on a mammogram with a malignant calcification remains a benign crop; any-malignant
aggregation applies only to the mammogram endpoint. Both models get exactly the
same saved crop bytes, original lesion labels, canonical image grouping and patient
clusters. No image-level F1 or end-to-end pipeline gain is claimed by this experiment.

The new preflight requires the original manifest SHA, approved corrected SHA, saved
validation fingerprints and original classifier SHA. It reads only train/val pixels:

1. Check original all-split metadata isolation and exact approved cohort contract.
2. Read all original train/val images, verifying dimensions and validation source hashes.
3. Reject exact-byte or identical decoded-grayscale raw aliases across patients or train/val. Record same-patient,
   same-split aliases without deleting lesion annotations.
4. For every lesion use existing CLAHE/pad utilities and the original JPEG-quality95
   encoding to match its existing saved crop byte-for-byte. Crop-number gaps caused
   by skipped original masks are supported by hash/geometry matching, not guessed indices.
5. Require exact file membership and labels; reject exact duplicate crop bytes across
   patients/splits or with conflicting labels. Record same-patient/same-label repeats.
6. Bind source/crop hashes, lineage, code, lock, package versions, config and checkpoint
   to the run and resume identity. No test-image directory is enumerated or read.

Exact JPEG-byte checks may reveal codec/preparation differences. They fail closed;
do not silently recrop, drop cases or weaken hashes. Exact-byte and decoded-pixel checking do not
prove absence of perceptual near-duplicates. Cross-split pixel/derived-crop identity checks and
actual2375/405prepared files are **not yet verified locally**: the original train
JPEGs, prepared crops and baseline checkpoint are not staged here. Saved validation
metadata/fingerprints do not substitute for this required current-pixel preflight.

## Reproducible experiment and decision

`ankh-classifier-experiment` defaults to `preflight`; training/evaluation require
CUDA with no CPU fallback. Fresh private outputs only; one exclusive training claim
prevents automatic restarts or a second run. The 30epoch/patience8 bound is fixed.
If fitting stops before a resumable checkpoint exists, stop rather than start again.

Before fitting, load the original B4 and replay all405crops. F1 and AUC at .44 must
agree with the saved anchors within1e-6; otherwise stop to investigate data/software
replay drift. Do not substitute historical scores for this paired baseline.

Primary comparison: binary malignant F1 at fixed .44 on the identical405crops.
Report AUC/AP, precision/sensitivity/specificity, confusion counts, Brier/ECE,
ROC/PR coordinates and mass/calcification metrics. Also report each checkpoint's
selected validation threshold separately, using the unchanged selection protocol;
never fit thresholds to the historical holdout or replace historical .44/.36 settings.

Use1000paired patient-cluster bootstrap replicates, seed42, to report a95%percentile
interval for the fixed-.44F1 difference. All images/lesions from a sampled patient
move together. This does not undo repeated validation epoch/threshold selection.

A candidate merits future pipeline validation only if fixed-.44F1 gains≥.01, AUC
drops≤.01, calcification F1 does not worsen, and the bootstrap lower bound is positive.
Otherwise record rejection/inconclusive without another trial. Reaching .89 is
reported separately and is not clinical readiness. No independent generalization
claim follows; a later claim-driven program needs an independent patient-isolated
cohort/protocol rather than reopening the old holdout.

Outputs: `identity.json` (private input lineage/hashes), `preflight.json`,
`training_claim.json`, `runtime.json`, paired prediction JSONs, training.log,
`training/{settings.json,pretrained_source.json,metrics.json,best.pt,last.pt}`,
`training_complete.json`, and `comparison.json`. `last.pt` contains optimizer,
scheduler, AMP scaler, epoch, RNG states, early-stop state and data identity.
`best.pt` contains the selected classifier; originals are never output destinations.

Resume must use the same paths/config/revision/environment/data/device and unchanged
settings. A changed weight decay or input identity is rejected. CUDA deterministic
algorithms are requested; an unsupported deterministic operation stops execution.
Recorded inference wall times include data loading and inference without a dedicated
warmup benchmark; do not infer precise deployment latency or training speedup from them.
Training completion records the finishing session's wall time and peak allocated memory;
training.log records epoch progress. Hardware/kernel changes can still limit bitwise replay.

Planning compute: one16GBT4-class GPU, batch16/380pixels,≤30epochs. Roughly0.5–2GPU-hours
is an **unmeasured planning range**; unchanged weight decay adds negligible compute.
Original-image audit, hashing, transfers and checkpoint I/O add CPU/storage time and
can be substantial. No paid resource was provisioned, no dollar estimate is asserted.

## Exact commands (not executed on a real dataset/GPU here)

First use the Windows/Colab setup in [the uv guide](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/PYTHON_UV_GUIDE.md), select
this branch/reviewed commit, and copy the TOML to private storage. Supply `prepared`
(original manifest plus classifier/train and classifier/val; extract only these
development members from the saved archive, leaving test images unopened), `raw_root` (original
Kaggle JPEGs for both development splits), approved manifest, saved fingerprints,
original classifier checkpoint, and a fresh persistent `out`. Do not Run all in the
historical notebook or put training logic into cells. Notebook cells only launch Python.

Windows CPU source checks:

```powershell
uv sync --locked
uv run --locked pytest -q
uv run --locked ankh-classifier-experiment --help
```

Colab setup cell: `%pip install uv==0.13.5`; mount Drive with its standard UI.
In a `%%bash` cell, after authenticated checkout and private config preparation:

```bash
set -euo pipefail
cd /content/ankh-github-workflow
uv python install 3.11
uv sync --locked --no-group cpu --group gpu
uv run --locked --no-group cpu --group gpu python -c "import torch; assert torch.cuda.is_available(); print(torch.__version__, torch.cuda.get_device_name(0))"
uv run --locked --no-group cpu --group gpu pytest -q
ANKH_CONFIG=/content/drive/MyDrive/Ankh_Grad_Project/private_configs/4a_b4_weight_decay_v1.toml
uv run --locked --no-group cpu --group gpu ankh-classifier-experiment --config "$ANKH_CONFIG" --stage preflight
uv run --locked --no-group cpu --group gpu ankh-classifier-experiment --config "$ANKH_CONFIG" --stage train
```

`train` automatically performs the paired comparison after completion. If interrupted,
resume **the same** claimed run, using identical code/config/data/environment:

```bash
uv run --locked --no-group cpu --group gpu ankh-classifier-experiment --config "$ANKH_CONFIG" --stage train --resume
# Only if fitting completed but its comparison was interrupted/not written:
uv run --locked --no-group cpu --group gpu ankh-classifier-experiment --config "$ANKH_CONFIG" --stage evaluate
```

A completed comparison cannot be overwritten. Repeat GPU-group options on every uv
command so defaults do not reinstall CPU Torch. Retain output in Drive, not `/content`.
Preflight and execution must use the same locked environment and config; a different
CPU-local preflight identity cannot silently stand in for the target GPU environment.

## Beginner handoff

**Fine-tuning** updates an ImageNet-pretrained network on mammography crops. This
experiment starts fresh from the same ImageNet weights and seed as the original recipe;
it does not extend the historical best.pt. **Learning rate** controls update size;
it remains1e-4. **Weight decay** shrinks weights during optimizer updates; we increase
it tenfold to test stronger regularization, not to guarantee better generalization.

**Augmentation** varies training inputs (flips/rotation/brightness) without creating
new patients; existing transformations stay unchanged. **Class imbalance** means
1400benign versus975malignant training crops; focal weighting already addresses it,
so adding a new sampler at the same time would confound this experiment.

An **epoch** is one pass through training crops. **Early stopping** ends fitting
when validation F1 has not improved for8epochs; extra epochs are not automatically
better. **Checkpoints** preserve the selected model (`best.pt`) or interrupted
training state (`last.pt`). **Validation F1** balances malignant-class precision
and recall at a threshold; it differs from image/patient-level F1 and depends on
selection. **Overfitting** means fitting training examples better without sustained
improvement on separate patients—the original learning curve suggests this risk.

Learn controlled experiments, correct metric units, annotation lineage, split/byte
leakage checks, optimizer regularization, deterministic resume and honest uncertainty.
A data-free exercise: run `uv run --locked pytest -q vision/tests/test_training_resume.py`.
It uses a tiny synthetic network to prove resume equivalence at both decay values;
it does not train EfficientNet or prove medical performance.

Knowledge check:

1. What is the difference between learning rate and weight decay?
2. Why must a benign lesion crop keep its label when another lesion on the same image is malignant?
3. If selected-threshold F1 improves but fixed-.44F1 and its patient-bootstrap interval do not support a gain, what decision should you make?

## Actual verification

Final CPU suite: **42passed in32.22s**. Includes exact interrupted/resumed tiny-network
training at both weight decays, rejection of changed decay/data identity, unchanged
predictions/RNG after loss logging, strict crop provenance and decoded-image duplicate detection, one-run claims and a fake
end-to-end paired-report workflow. Compilation, imports, command help, lock and diff
checks passed. Dependencies and `uv.lock` are unchanged. See `task4a_preparation.json`.
No B4 training, new checkpoint, new baseline inference or candidate metric has been
produced. Current environment has no NVIDIA devices or connected GPU execution session;
previous Colab access failed with CONNECT403 and was not retried for this task.
Only metadata/annotation reconciliation is verified here; real-image/crop/checkpoint
preflight, GPU memory, compute estimates and any performance benefit remain unverified.
