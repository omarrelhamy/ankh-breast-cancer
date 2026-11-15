# Task 3D execution: data-integrity block before inference

15 November 2026. **Task incomplete. Classification: inconclusive / not executed.**

The free Colab GPU route worked. Actual input staging uncovered a scientific data
identity problem: 355 validation series UIDs represent only 348 distinct JPEG byte
streams. Seven duplicate pairs belong to five patients. Three pairs assign different
mammogram-level truths to the same image because mass and calcification lesion rows
are attached to separate UIDs. Patient IDs remain isolated across manifest splits;
this finding is not evidence of cross-patient leakage.

The maintained experiment preflight at `450dff8619221843567b05af671375f2e7a020b6`
exited **2** with `Experiment stopped: Duplicate original image bytes within validation`.
The source guard remains intact. No model was loaded for real-artifact inference,
no prediction pair was produced, and no acceptance gate or performance improvement
can be assessed. F1/AUC, inference latency, GPU model memory and bootstrap results
are unavailable. This is not evidence that tiling helps or harms either model.

## What actually ran

| Check | Observed result |
| --- | --- |
| GPU service | Existing signed-in Google Colab, free Tesla T4, 15,360 MiB; driver 580.82.07 |
| Environment | uv 0.13.5, managed Python 3.11.17, Torch 2.14.1+cu130, CUDA 13.0 |
| Source | Exact Git commit/tree reconstructed and verified from authorized GitHub connector objects; 65 text blobs verified; two unrelated binary Sprint 1 reports omitted with skip-worktree |
| Lock | Locked GPU group plus notebook extra installed; `uv lock --check` passed |
| Syntax/tests | Compilation passed; 23 tests passed in 21.42 seconds in the locked Colab environment |
| Manifest | Frozen SHA256 matched; 405 validation lesions / 355 UIDs / 183 patients; patient and UID split isolation passed |
| Checkpoints | Both original SHA256 values matched before staging; no checkpoint writes |
| Source originals | Original workflow traced to `awsaf49/cbis-ddsm-breast-cancer-image-dataset`; Colab Kaggle cache supplied original JPEGs |
| Staging | All 355 validation UIDs copied; original dimensions matched manifest; local and persistent-copy hashes matched source |
| Uniqueness | Failed: 348 unique hashes, 7 duplicate pairs, 14 affected UIDs, 5 affected patients, 3 conflicting image-truth pairs |
| Tile budget audit | Maximum 55 passes/image; 10,744 candidate passes over the UID cohort; within 64-pass cap |
| Maintained preflight | Failed closed with duplicate-byte error, exit 2 |
| Genuine paired inference | **Not started: 0/355 pairs; no real-model results** |

The orchestration first stopped on its own complete-cohort uniqueness check. A
separate invocation of the unchanged maintained CLI then independently reproduced
the duplicate rejection. Its preflight scans only validation images. The original
manifest and historical holdout remain unchanged. No training, threshold search,
model promotion, holdout inference, genetics or dashboard work occurred. No paid
infrastructure was provisioned and no charges were authorized.

The previously named scratch-only Task 3C report and resource-check JSON were absent
from this workspace and experiment commit. Their earlier resource blockers were
rechecked directly; they were not treated as current proof of artifact identity.

## Verified fingerprints

| Artifact | SHA256 |
| --- | --- |
| Frozen manifest | `c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925` |
| Prepared archive | `d31a66f8bb5b52cd3c2025093d409c062fdd2f1abb54006737db8d17f3b2edb6` |
| Original detector | `108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5` |
| Original classifier | `7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa` |
| uv.lock | `8155342903ce9572d57e7cb4e42b7370b5009be0f3b5bc3890fdb0fb6dcb0e03` |

No historical raw-JPEG hash list was available. Current source bytes were hashed
and checked against both staged copies and the manifest dimensions; this does not
establish a historical byte-for-byte match to images used in earlier runs.

## Concrete proposed correction, prepared but not used

A separate private `PROPOSED_validation_manifest_v2_NOT_EXECUTED.csv` is saved.
It maps identical-byte, same-patient validation UIDs to a deterministic canonical
UID and brings their existing lesion rows together. It preserves all **405 lesion
labels and boxes** and all **183 patients**, while representing **348 mammograms**.
No lesion is relabeled or deleted. The existing image-truth rule, any malignant
lesion, then gives 160 malignant / 188 benign images, versus the old UID-based
163 / 192. This is a correction of the grouping unit, not a fitted threshold.

Proposal SHA256: `5f641d2cd7a73d25d15ab4aedd30653685fbc9db7cf12a5c9489723937b3fded`.

Executing this proposal requires an explicit development-protocol amendment because
the preregistration fixes the original manifest hash and 355-image cohort. The new
manifest must have its own frozen hash/count contract; the duplicate guard should
continue to reject duplicate image bytes. The original manifest, historical results
and holdout must remain archived unchanged. This PR does not implement or execute
that amendment, weaken guards, or claim the prepared v1 experiment completed.
No external access restriction remains at the current stopping point.

## Evidence and learning handoff

[Private execution evidence](https://drive.google.com/drive/folders/1ywSpJVjhkmZRIDYTltf5wLJT94-4txy0)
contains the execution claim/log, hardware and environment records, input hashes,
full validation fingerprints, duplicate/annotation diagnosis, frozen configuration,
maintained-preflight log, aggregate status, and proposed manifest.
[Live execution notebook](https://colab.research.google.com/drive/1KVceoM5ii-JCXK-bcRx4U4HIXR7BdoaS)
records the actual commands and outputs. Originals were saved under the existing
`02_Data_and_Audit/task3d_original_validation_v1/jpeg` directory; source export and
orchestration are under `04_Code_Archives`. Identifiers, images, manifests and
checkpoints stay in private Drive; only aggregate evidence is included in Git.

The notebook orchestrates work; maintained `.py` modules perform validation.
`pyproject.toml` declares dependencies, `uv.lock` fixes their resolved versions,
`uv sync --locked --no-group cpu --group gpu --extra notebook` installs the GPU
project environment, and `uv run` launches its Python 3.11 child process independently
of Colab's Python 3.13 kernel. Repeating the GPU selection prevents an unintended
switch to the default CPU Torch group. These checks establish environment and
artifact readiness, not model accuracy.

A series UID identifies a dataset record, not necessarily a distinct physical
mammogram. Hashing found that seven images were represented twice. A single image
could therefore be counted once as benign and once as malignant when its different
lesions were split across UIDs. This affects interpretation of historical UID-based
validation scores; it does not retrospectively rewrite those scores or justify
reopening the frozen holdout. The model hypothesis remains untested. The next
scientific decision is whether to approve the prepared development-only grouping
correction and amended cohort contract, while keeping weights and thresholds fixed.
