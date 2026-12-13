# Vision pipeline — lesion detection and classification

> Run commands from the repository root with `src` on the import path: `export PYTHONPATH=src` (Windows PowerShell: `$env:PYTHONPATH='src'`). See the [root README](../../README.md).

Implements a **two-stage vision research prototype**. The original report proposed YOLOv8x; actual saved Colab results used **YOLOv8s** on available GPU compute. Do not use a YOLOv8x example command as evidence the x model was trained.

```
Grayscale mammogram
  -> CLAHE (OpenCV clipLimit=2.0, tileGridSize=(8,8))
  -> YOLOv8 detection (one class: lesion; output boxes)
  -> padded lesion crop
  -> EfficientNet-B4 (benign / malignant)
  -> schema_version 1.0 JSON + annotated image
```

## Python and uv execution

See [the setup and learning guide](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/PYTHON_UV_GUIDE.md) for locked installation, standard commands, TOML configuration, Windows and Colab guidance. From the repository root: `uv sync --locked`, then `uv run --locked pytest -q`. This does not require data or checkpoints. Historical training and holdout execution remain closed.

## What is CLAHE?
Contrast Limited Adaptive Histogram Equalization enhances **local** contrast. It is not a tumor detector. The exact source is `common.py:apply_clahe()`; the function is invoked by `prepare_data.py` when writing detector images and lesion crops, and by `pipeline.py` when receiving a new scan. Its benefit vs no enhancement is **not yet measured** with an ablation experiment.

## Current handoff

Imaging technical evaluation is complete. See [locked M3 results](../../docs/evidence/M3_RESULTS_AND_EVIDENCE.md), [artifact navigation](../../docs/README.md) and [repository checks](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/VERIFICATION.md). No new training, data preparation or holdout execution is needed for this handoff.

The generic `pipeline.py` CLI retains historical defaults: detector confidence 0.10 and classifier checkpoint threshold 0.44. It does **not** reproduce final scores by itself. The frozen final wrapper uses a 0.01 proposal floor, retains the top 10 proposals, filters exported confidence at 0.05, and consistently applies classifier threshold 0.36 to output labels and image aggregation. The [executed evaluator](https://drive.google.com/file/d/1dpXnsHh1uBlljFSE6BX7VRY1-E1lVZ_d/view?usp=drivesdk), archived source and hashed configuration are the final-protocol record; do not rerun them. Source defaults and weights are unchanged.

## Prepare and test locally
For source checks only, run `python -m compileall -q src/vision` and `python -m pytest -q tests/vision` from the repository root. The tests use synthetic fixtures, not medical datasets or saved checkpoints. CI targets Python 3.11; this handoff also passed on Python 3.12.14.

The preparation and training commands below are historical developer reference, not instructions for the completed milestone. Do not rebuild the prepared dataset or rerun the completed holdout. Run reference commands from the `src/vision/` directory:
```bash

# Legacy pip setup must run from the repository root:
# python -m pip install -r src/vision/requirements.txt
# Prefer uv sync --locked at the root.
python prepare_data.py --root /path/to/cbis-ddsm --inspect
python prepare_data.py --root /path/to/cbis-ddsm --out data --seed 42 --overlap-policy test-priority
```
Data is sourced from the CBIS-DDSM Kaggle JPEG conversion. Dataset and model weights must not be committed. Run with `--overlap-policy test-priority` only after reviewing the detected cross-split patient overlap, and inspect resized lesion masks before treating derived scores as independent benchmarks.

## Training
```bash
# Start new runs in fresh directories.
python train_detector.py --data data/detector/dataset.yaml --model yolov8s.pt --name yolov8s_run_01 --imgsz 1024 --batch 8 --epochs 50
python train_classifier.py --data data/classifier --out runs/classifier/run_01 --epochs 30 --batch 16 --workers 2
```

Training and model selection use validation. Holdout evaluation belongs in a separate frozen protocol.

Resume interrupted training with the same command plus `--resume <same-run>/last.pt` for the classifier
or `--resume <same-run>/weights/last.pt` for the detector. Keep the original output and dataset paths
and training settings. A classifier resume requires both `best.pt` and `last.pt`. A detector resume
requires a checkpoint that still contains optimizer state. The historical runs are complete.

The final system is trained and evaluated by the phase scripts in
[experiments/kaggle/](../../experiments/kaggle/) (see the main README). The old Colab notebook for the
November baseline was removed; it is in Git history before the final-release PR. Use the raw original
JPEG for inference so CLAHE is applied once.

## Inference
```bash
python pipeline.py --image scan.jpg --detector /path/to/actual_detector_best.pt --classifier /path/to/actual_classifier_best.pt --out results/
```
The output JSON includes lesion boxes, detector scores, classification probabilities and threshold. Using the command is not itself proof that a working demonstration was completed: verify and archive real output examples alongside their checkpoint identities.

## Evaluation and limitations
- Detector mAP@0.5 and recall assess bounding-box quality; EfficientNet F1/AUC assess crop classification. They are not interchangeable.
- YOLO outputs bounding boxes, **not pixelwise segmentation**.
- A lesion missed by YOLO will not reach EfficientNet; measure true end-to-end performance separately from classification on annotated crops.
- Historical validation and final heldout results are distinguished in [PROJECT_STATE.md](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/PROJECT_STATE.md); neither is external-site clinical validation.
- Research prototype only; no clinical use or confirmed breast-cancer subtype.
