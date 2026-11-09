# Vision pipeline — lesion detection and classification

Implements a **two-stage vision research prototype**. The original report proposed YOLOv8x; actual saved Colab results used **YOLOv8s** on available GPU compute. Do not use a YOLOv8x example command as evidence the x model was trained.

```
Grayscale mammogram
  -> CLAHE (OpenCV clipLimit=2.0, tileGridSize=(8,8))
  -> YOLOv8 detection (one class: lesion; output boxes)
  -> padded lesion crop
  -> EfficientNet-B4 (benign / malignant)
  -> schema_version 1.0 JSON + annotated image
```

## What is CLAHE?
Contrast Limited Adaptive Histogram Equalization enhances **local** contrast. It is not a tumor detector. The exact source is `common.py:apply_clahe()`; the function is invoked by `prepare_data.py` when writing detector images and lesion crops, and by `pipeline.py` when receiving a new scan. Its benefit vs no enhancement is **not yet measured** with an ablation experiment.

## Prepare and test locally
Run from the `vision/` directory using Python 3.11:
```bash
python -m pip install -r requirements.txt
python prepare_data.py --root /path/to/cbis-ddsm --inspect
python prepare_data.py --root /path/to/cbis-ddsm --out data --seed 42 --overlap-policy test-priority
python -m pytest -q tests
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

The [Colab workflow](../notebooks/Ankh_Vision_Workflow.ipynb) restores and audits the saved dataset
before training and checks both historical best checkpoints by SHA-256. Use the raw original JPEG
for inference so CLAHE is applied once.

## Inference
```bash
python pipeline.py --image scan.jpg --detector /path/to/actual_detector_best.pt --classifier /path/to/actual_classifier_best.pt --out results/
```
The output JSON includes lesion boxes, detector scores, classification probabilities and threshold. Using the command is not itself proof that a working demonstration was completed: verify and archive real output examples alongside their checkpoint identities.

## Evaluation and limitations
- Detector mAP@0.5 and recall assess bounding-box quality; EfficientNet F1/AUC assess crop classification. They are not interchangeable.
- YOLO outputs bounding boxes, **not pixelwise segmentation**.
- A lesion missed by YOLO will not reach EfficientNet; measure true end-to-end performance separately from classification on annotated crops.
- Historical detector and classifier scores are validation results, as listed in `PROJECT_STATE.md`.
- Research prototype only; no clinical use or confirmed breast-cancer subtype.
