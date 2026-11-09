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
python prepare_data.py --root /path/to/cbis-ddsm --out data
python -m pytest -q tests
```
Data is sourced from the CBIS-DDSM Kaggle JPEG conversion. Dataset and model weights must not be committed. Run with `--overlap-policy test-priority` only after reviewing the detected cross-split patient overlap, and inspect resized lesion masks before treating derived scores as independent benchmarks.

## Training
```bash
# Example chosen for a smaller GPU; actual run settings and weights must be verified.
python train_detector.py --data data/detector/dataset.yaml --model yolov8s.pt --name yolov8s_lesion --imgsz 1024 --batch 4
python train_classifier.py --data data/classifier --epochs 30 --batch 16
```

**This review branch:** the training scripts evaluate on validation by default. Use `--evaluate-test` only for the final held-out assessment after model settings are frozen. Both scripts support resuming interrupted training; classifier checkpoints include optimizer and RNG state. Do not evaluate the test set repeatedly while tuning.

## Inference
```bash
python pipeline.py --image scan.jpg --detector /path/to/actual_detector_best.pt --classifier /path/to/actual_classifier_best.pt --out results/
```
The output JSON includes lesion boxes, detector scores, classification probabilities and threshold. Using the command is not itself proof that a working demonstration was completed: verify and archive real output examples alongside their checkpoint identities.

## Evaluation and limitations
- Detector mAP@0.5 and recall assess bounding-box quality; EfficientNet F1/AUC assess crop classification. They are not interchangeable.
- YOLO outputs bounding boxes, **not pixelwise segmentation**.
- A lesion missed by YOLO will not reach EfficientNet; measure true end-to-end performance separately from classification on annotated crops.
- Historical scores are labeled **reported** in `PROJECT_STATE.md`, pending confirmation against raw artifacts.
- Research prototype only; no clinical use or confirmed breast-cancer subtype.
