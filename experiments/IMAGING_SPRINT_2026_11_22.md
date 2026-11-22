# Imaging sprint execution audit — 22 November 2026

**Incomplete: blocked before real model inference/training. No new F1 result.** Issue #15; decision deadline 26 November 2026.

## Executed and verified

- Read repository rules, README, project state, PRs #10–13 and Issue #15. All four dependency PRs remain open and unmerged.
- Restored 78 text blobs through the authorized GitHub connector; verified Git blob/tree identities and exact commit `2e0cca40d80511967f34c1a006ce07aa398cb3e5`. Two unrelated historical binary academic reports were omitted. Local source was clean.
- Installed the locked CPU environment using `uv sync --locked`. Actual `uv run --locked pytest -q`: **42 passed in 19.65s**. Compilation passed; Torch reports CUDA unavailable; `nvidia-smi` is absent. Tests verify engineering safeguards, not model accuracy.
- Downloaded frozen manifest, saved fingerprints and corrected validation manifest. Maintained `load_amendment` verified all three hashes and regenerated identical corrected annotations. All 405 validation lesions / 183 patients remain; 355 source UIDs group into 348 unique mammograms (188 benign, 160 malignant). Training metadata contains 2375 lesions / 1034 patients. Zero patient overlap across splits. Test metadata was used only for isolation; no holdout pixels were read.
- Downloaded both original checkpoint files read-only and independently rehashed their bytes. YOLO: `108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5`; B4: `7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa`. Both match.
- Opened the existing signed-in [Colab execution notebook](https://colab.research.google.com/drive/1KVceoM5ii-JCXK-bcRx4U4HIXR7BdoaS), attempted T4 connection, inspected session manager, then made one reload/reconnect attempt. **The runtime subsequently connected to a GPU backend**, with T4 configured. The current cell reached the Drive permission dialog. Historical notebook outputs are explicitly **not** current execution evidence.
- Saved a verified source export with exact commit content in the existing private Drive code-archive folder. No GitHub token is needed for source restoration.

## Hard blockers and limits

Colab initially showed **Connecting / Allocating runtime** and no active sessions, but subsequently **connected to a Python 3 Google Compute Engine GPU backend**. The blocking step is now **Drive mount authorization**. Automatic approval review rejected clicking “Connect to Google Drive” because it grants notebook code broad permission to read and modify Drive files; the review requires explicit approval of that access scope. The dialog remains pending. No permission bypass was attempted. This is not a GPU allocation, quota, bot-detection or HTTP403 block.

The Drive connector rejects `prepared_data_clean_v1.zip`: **HTTP413**, 999049545 bytes exceeds its 268435456-byte limit. No prepared crop archive was downloaded/extracted. A working Colab Drive mount can use the existing archive directly, without this connector transfer.

Original train/validation pixel identity, prepared crop membership/geometry/JPEG bytes, GPU memory and current real-artifact preflights remain **unverified**. Saved fingerprints/metadata and checkpoint hashes do not substitute for them.

## Results and selection

| Endpoint | Historical before | Current after |
| --- | ---: | --- |
| B4 malignant lesion-crop validation F1, 405 crops, threshold .44 | .726790 | Unmeasured |
| ResNet-50 lesion-crop validation F1 | .7547 | No new experiment |
| Matched historical B4 / ResNet pipeline mammogram F1 | .6302 / .6313 | Unmeasured |
| Corrected 348-mammogram original / tiled paired F1 | No completed pair | Unmeasured |

Historical UID-based pipeline scores are not substitutes for corrected-cohort paired inference. There is no new detection/calcification recall, false-positive burden, pipeline AUC, latency, crop subgroup comparison or bootstrap interval. No additional experiment is justified without results.

Retain **original YOLOv8s + original EfficientNet-B4** provisionally. ResNet's historical crop advantage did not establish a meaningful pipeline advantage. No new model is promoted, no 0.80 claim is made, and the 26 November selection/freeze milestone is incomplete. Frozen one-time holdout results remain archived and excluded from selection; no holdout rerun occurred.

## Exact continuation

Approve the existing notebook's Drive mount permission (code can read and modify Drive files), then continue in the connected GPU runtime. Use PR#13's pinned source (which contains #10–12), GPU uv group and persistent new output/config paths. Run corrected-v2 strict preflight, then original-vs-tiled validation. For B4, stage only development crops and original development JPEGs; strict crop preflight and fresh .44 baseline replay must pass before the single prepared weight-decay trial. Preserve the one-run claim and resume identity. No merge, threshold change, extra trial or final holdout run is authorized by this report.

Machine-readable aggregate evidence: [imaging_sprint_2026_11_22.json](imaging_sprint_2026_11_22.json). No patient identifiers, images, weights or credentials are committed.
