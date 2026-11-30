# ANKH imaging GPU input recovery | November 30

The P2 and staged B4 jobs now have verified inputs. The existing Colab notebook connected to a T4 GPU. The browser disallows local file uploads, and automatic approval review requires explicit user authorization for a transfer of the scoped project inputs through short-lived links. The transfer was paused before execution. GPU training, fresh candidate scores and train-derived checkpoints are pending. The frozen YOLOv8s and B4 remain the selected models.

| Development endpoint | Frozen F1 | Latest measured candidate F1 | Target |
| --- | ---: | ---: | ---: |
| YOLO localization, 348 mammograms and 405 lesions | 0.2040 | 0.2040 after grouped cached calibration. P2 is unmeasured. | ≥0.75 |
| Standalone EfficientNet-B4, 405 crops | 0.7268 | 0.7268 after grouped cutoff calibration. Staged training is unmeasured. | ≥0.80 |
| B4 + ResNet, 405 crops | 0.7578 fixed blend | 0.7533 grouped blend, malignant recall 78.24% → 83.53% | — |
| Full pipeline, 348 mammograms | 0.6459 | 0.6476 low-confidence rescue, 136/160 malignant calls and 124 benign false positives. Experimental only. | ≥0.75 |

The [supervisor comparison](IMAGING_CALIBRATION_FOLLOWUP_2026_11_30.md) includes precision, recall, confusion matrices, archived mAP and actual mammogram comparisons. Frozen YOLO found 42/197 calcifications and 123/208 masses, with 3.01 false positives per image. Comparable 348-image mAP and the trained-model ablations still require new inference. No hidden holdout data entered the evaluation.

## Verified inputs

- Recovered the original native P2 inputs from Kaggle's `awsaf49/cbis-ddsm-breast-cancer-image-dataset`, version 1. Requested just the selected JPEG members of the source archive and the source tables. Verified the exact 192 series selected by the runner, 96 per target subtype, against the frozen train split, DICOM-derived source dimensions, JPEG payloads and SHA-256 digests. The 234 lesion rows match the versioned source tables by series, patient and subtype. The one previously identified incomplete training mammogram remains excluded. The train JPEGs share neither series UID nor byte digest with the 355 archived development entries. Native patch geometry yielded 181 complete calcification-targeted and 190 mass-targeted positive patches before mining. A hard-negative patch requires separation from every known annotation in that source image. Its use does not establish absence of unannotated lesions. Hard-negative mining and detector training have yet to run.
- Reassembled both existing scoped transfers, matched their frozen SHA-256 digests and exercised full B4 crop extraction. The 2,375 training crops and 405 development crops passed the per-file lineage and digest check. The corrected manifest contains 348 distinct mammograms and 183 patients. Both frozen model weights matched their recorded hashes. [Original model export](https://drive.google.com/file/d/16Jk18_sOU9Xi5P6-xmqO92J3JUHh11gf/view) · [Frozen model digests and settings](IMAGING_ARCHITECTURE_2026_11_29.md)

The [scoped project inputs](https://drive.google.com/drive/folders/1S2fR0eTxPo5pTYZvfHrJJwR2qIUPgSCZ) contain the three split ZIPs below. Concatenate each part sequence in numeric order. The native train ZIP extracts to a `native-train/` directory and a `native-training-fingerprints.json` file.

| ZIP | Ordered part prefix | SHA-256 |
| --- | --- | --- |
| Native train | `native_p2_train_v1.part00` through `.part03` | `ca8c4cec6d9ac02f5693eba6a711bb32ee8b2dcc8eefdced1d88ca8434595232` |
| Native development | `detector_transfer.part00` through `.part05` | `37be9ea208bae52c9eca33ec55e0b69a15a3554d4e12b54b09c4885c6096a324` |
| B4 scoped crops | `ankh_dev_transfer.part00` through `.part03` | `08b0cd0a53352b7117e3b695d4373248cc3d734c7e9bd1492333af5c1041a519` |

## GPU entry points

Use the repository's locked GPU environment. Preserve each run directory between sessions. The detector runner validates and hashes the staged patches, keeps optimizer state, and resumes from its own `p2/weights/last.pt`. It records precision and recall by subtype and short-side band using the shared 1024-pixel reference geometry. The B4 runner keeps the earliest highest-development-F1 checkpoint across both stages and saves optimizer, scaler and epoch history in its `last.pt`. B4 uses a 0.00002 backbone and 0.0001 head learning rate. Each runner accepts `--resume` with its existing run directory. Source syntax, input extraction and native patch geometry were checked locally. CUDA training and runtime resume were unverified.

```bash
python -m vision.native_p2 \
  --yolo detector_best.pt --b4 classifier_best.pt \
  --manifest manifest.csv --corrected validation_manifest_v2.csv \
  --native-dev-archive detector-transfer.zip --raw-train native-train \
  --native-train-fingerprints native-training-fingerprints.json \
  --excluded-source-rows excluded_source_rows.json --out p2_native_run

python -m vision.staged_b4 \
  --archive scoped-crops.zip --b4 classifier_best.pt \
  --manifest manifest.csv --corrected validation_manifest_v2.csv \
  --cache pipeline_predictions.json --native-dev-archive detector-transfer.zip \
  --out staged_b4_run
```

[Original manifest, corrected manifest and proposal cache](IMAGING_PERFORMANCE_2026_11_30.md) · [Excluded source rows](https://drive.google.com/file/d/14_s8-nwU37fVuSGFc1nKDUYi0aSioh5X/view)
