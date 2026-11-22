# ANKH — Fast GPU execution handoff (22–26 November 2026)

**Status:** execution instructions ONLY. They are not a record of a Colab session, a completed run, or improved F1. The university team must use its authorized GPU environment. The project's previous automated Colab attempt failed via HTTP CONNECT 403.

## Exact immutable inputs and no-test rule

- Development train lesions: **2375**, validation lesions: **405**, validation patients: **183**. PR #12 specifies **348 unique original validation mammograms** after same-patient duplicate-image reconciliation; not 348 lesions.
- Frozen independent test: **709 mammograms / 349 patients**; it was already used once. **Never access test pixels, proposals or labels to select a model or tune thresholds.**
- Original detector SHA256: `108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5`.
- Original EfficientNet-B4 SHA256: `7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa`.
- Final-test outcomes remain frozen; do not substitute newer development results into the historical holdout report.

## Evidence locations already confirmed in connected Drive

- [ANKH Drive root](https://drive.google.com/drive/folders/1C3_0QRCaf-Ko4q_gne2PnN4_OyaK33PN)
- [Private configuration folder](https://drive.google.com/drive/folders/1qa8Mj7ByfrwubXuLq-tQyffWKFx7Iuj9) — `task3d_tiled_450dff8_v1.toml` exists
- [Approved corrected validation amendment](https://drive.google.com/drive/folders/1yfMJ78Wr1JsiyUIGMmG4yM7Aivc6Otr4) — `validation_manifest_v2.csv`, `annotation_lineage_v2.csv`, reconciliation JSON and config exist
- [Frozen closure folder](https://drive.google.com/drive/folders/1M22wmbsnLWFoZ4YGO-7cAEjMIwyki4-C) — historical evidence, NOT a development-tuning input

**Not yet verified:** full raw train/validation mammogram file bytes, prepared crop archive, original checkpoints and available GPU **in the same new execution environment**. Google Drive file listings alone do not meet this gate.

## Step I0 — human-accessible Colab preflight

1. Open a new *GPU* runtime; verify `!nvidia-smi`.
2. Mount the same linked project Drive in interactive Colab with `from google.colab import drive; drive.mount('/content/drive')`.
3. Checkout the **exact approved branch/commit for the chosen experiment** via the student's authenticated GitHub session. No tokens in notebooks or logs. The original notebook is historical — do NOT Run all.
4. In Colab:
   ```python
   %pip install uv==0.13.5
   ```
   Then from the repository root:
   ```bash
   uv python install 3.11
   uv sync --locked --no-group cpu --group gpu
   uv run --locked --no-group cpu --group gpu python -c "import torch; assert torch.cuda.is_available(); print(torch.__version__, torch.cuda.get_device_name(0))"
   uv run --locked --no-group cpu --group gpu pytest -q
   ```
5. Inspect experiment-private TOML configs and paths, original checkpoints/data and all SHA256 hashes using the committed preflight command. Do not invent missing files, alter split membership or silently substitute regenerated crops.

## Step I1 — tiled inference (23 Nov)

- Use the reviewed [PR #11](https://github.com/omarrelhamy/ankh-breast-cancer/pull/11) code with [PR #12](https://github.com/omarrelhamy/ankh-breast-cancer/pull/12) amendment; preserve their stacked dependency chain and commit lineage.
- First run the documented **development-only** preflight in `experiments/TASK3B_TILED_INFERENCE.md` (locate actual path in PR if renamed), with the private config. Only if gates pass, run paired original full-image vs tile-based validation inference with unchanged detector/classifier weights and thresholds.
- Log unmatched proposals, calcification recall, false positives per image, mammogram F1 and runtime. Abort if input identities or output folder guards fail. Do not infer gains from synthetic/unit tests.

## Step I2 — EfficientNet B4 regularization (24 Nov)

- Use reviewed [PR #13](https://github.com/omarrelhamy/ankh-breast-cancer/pull/13) prepared branch `experiment/4a-b4-weight-decay`. The exact run protocol is [Task 4A](https://github.com/omarrelhamy/ankh-breast-cancer/blob/experiment/4a-b4-weight-decay/experiments/TASK4A_B4_WEIGHT_DECAY.md).
- Required private configuration: `/content/drive/MyDrive/Ankh_Grad_Project/private_configs/4a_b4_weight_decay_v1.toml` **only if user has placed and verified it there**.
- Once environment and private configuration are verified:
  ```bash
  ANKH_CONFIG=/content/drive/MyDrive/Ankh_Grad_Project/private_configs/4a_b4_weight_decay_v1.toml
  uv run --locked --no-group cpu --group gpu ankh-classifier-experiment --config "$ANKH_CONFIG" --stage preflight
  uv run --locked --no-group cpu --group gpu ankh-classifier-experiment --config "$ANKH_CONFIG" --stage train
  ```
- One science-factor change: AdamW weight decay `1e-4 → 1e-3`, training and validation only; original classifier baseline .44 threshold must replay first. Store private outputs to Drive and honor the one-run safeguard. If preflight cannot pass, do not execute.

## Step I3/I4 — decide and freeze by 26 Nov

- Compare paired results against the registered gate in each PR; report confidence/uncertainty and crop-level vs pipeline-level F1 **separately**.
- Goal F1 .80 on **lesion-crop validation** is aspirational, not a guarantee. Existing best **ResNet .7547 on 405 validation crops** was not chosen for the overall system.
- If no reliable improvement, retain the original baseline and document the rejected/inconclusive trials; proceed to the genomic/dashboard milestone.
- Do not start new broad sweeps or touch the historical frozen holdout in this sprint.

## User must provide

A legitimately authenticated interactive GPU session with Drive mounted, repo checkout and original development-only datasets/checkpoints staged. The AI assistant cannot start a Colab runtime through the GitHub connector or infer access from Drive metadata.
