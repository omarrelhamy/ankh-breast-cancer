# Vision pipeline: YOLOv8x lesion detection + EfficientNet-B4 classification

Implements the two vision stages from the Sprint 1 report. Output is one JSON per
mammogram (box + malignancy probability per lesion) for the Sprint 2 genomic combiner.

```
mammogram -> CLAHE -> YOLOv8x (lesion boxes) -> crop -> EfficientNet-B4 (Focal Loss) -> JSON + annotated image
```

## Setup
A GPU is strongly recommended (Google Colab or Kaggle notebooks work).
```bash
pip install -r requirements.txt
```

## 1. Get the data
Download the Kaggle CBIS-DDSM JPEG dataset (`awsaf49/cbis-ddsm-breast-cancer-image-dataset`).
It should contain `csv/` and `jpeg/`. Check your copy matches what the script expects:
```bash
python prepare_data.py --root /path/to/cbis-ddsm --inspect
```
Then convert it (patient-level train/val/test split, CLAHE, boxes from ROI masks):
```bash
python prepare_data.py --root /path/to/cbis-ddsm --out data
# quick debug run: add --limit 50
```

## 2. Train
```bash
# Stage 1: detector (use --model yolov8s.pt --epochs 5 for a smoke test first)
python train_detector.py --data data/detector/dataset.yaml --model yolov8x.pt --imgsz 1024 --batch 4

# Stage 2: classifier (Focal Loss, gamma = 2.0)
python train_classifier.py --data data/classifier --epochs 30 --batch 16
```
The detector prints test mAP@0.5. The classifier picks its decision threshold on the
validation set only, then reports F1 / precision / recall / AUC on the test set and
whether the project target (F1 > 0.85) is met. Results are saved in `runs/`.

## 3. Run end to end
```bash
python pipeline.py --image scan.jpg \
  --detector runs/detector/yolov8x_lesion/weights/best.pt \
  --classifier runs/classifier/best.pt --out results/
```
Example output (`results/scan.json`):
```json
{"schema_version": "1.0",
 "image": {"path": "scan.jpg", "width": 3000, "height": 4800},
 "lesions": [{"id": 1, "bbox_xyxy": [812.0, 1530.5, 1104.2, 1790.0],
              "detection_confidence": 0.8123, "malignancy_probability": 0.7421, "label": "malignant"}],
 "summary": {"num_lesions": 1, "max_malignancy_probability": 0.7421,
             "overall_label": "malignant_suspected", "classifier_threshold": 0.45}}
```

## Tests
```bash
pytest -q tests
```

## Notes and known limits
- Detector images are saved at most `--max-side` (default 1536 px) on the long side to keep
  training manageable; classifier crops are cut from the full-resolution CLAHE image.
- Detection uses a deliberately low confidence threshold (0.10) because a lesion the detector
  misses is never classified. Report detection recall separately from classification F1.
- Detection is single-class ("lesion"); benign vs malignant is decided only by Stage 2.
- Ultralytics YOLOv8 is licensed AGPL-3.0. Check with Ankh Bio before any commercial deployment.
- This is decision support for research, not a diagnostic device.
