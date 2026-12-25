# Vision pipeline

Run commands from the repository root with `src` on the import path: `export PYTHONPATH=src`
(Windows PowerShell: `$env:PYTHONPATH='src'`). Setup is in the [root README](../../README.md).

## Final system (`system.py`)

```
Mammogram
  -> CLAHE (clipLimit=2.0, tileGridSize=(8,8))
  -> mass boxes from YOLOv8s at 1536 px + calcification boxes from YOLOv8s on 1024 px tiles
  -> merged with NMS, top 10 kept
  -> EfficientNet-B4 on each padded crop (benign / malignant / normal)
  -> flagged when any malignant probability reaches 0.1976
  -> optional U-Net outline inside mass boxes
```

The [phase scripts](../../experiments/kaggle/) train and evaluate it. Results and limits are in
the root README.

| Module | Role |
| --- | --- |
| `prepare_data.py` | CBIS-DDSM to detector and classifier data, split by patient |
| `make_calc_tiles.py`, `mine_normal.py` | Calcification tiles; detector crops of normal tissue |
| `train_detector.py`, `train_classifier3.py` | Training of the final models |
| `detector_eval.py`, `decision_rule.py` | Whole-system evaluation; choice of the frozen rule |
| `lesion_segmentation.py` | U-Net outlines: build, train, evaluate, inference |
| `system.py`, `download_weights.py` | Inference with the released weights |
| `pipeline.py`, `train_classifier.py`, `evaluate.py` | November two-model baseline |
| `tiled_experiment.py`, `classifier_experiment.py`, `feature_knn.py`, `knn_inference.py`, `cached_postprocess.py`, `cohort_amendment.py` | Finished November experiments, kept to reproduce their records |

## CLAHE

Contrast Limited Adaptive Histogram Equalization raises **local** contrast. It does not detect
tumours. `common.apply_clahe()` is used both when the training data is written and at inference,
so apply it once: give the pipeline the raw original image. Its benefit over no enhancement was
not measured with an ablation.

## Prepare data and train

```bash
python -m vision.prepare_data --root /path/to/cbis-ddsm --inspect
python -m vision.prepare_data --root /path/to/cbis-ddsm --out data --split-manifest configs/splits/cbis_ddsm_split_manifest.csv
python -m vision.train_detector --data data/detector/dataset.yaml --model yolov8s.pt --name yolov8s_run_01 --imgsz 1536 --batch 4 --epochs 50
```

To resume, repeat the command with `--resume <run>/last.pt` (classifier) or
`--resume <run>/weights/last.pt` (detector) and keep the paths and settings unchanged. A
classifier resume needs `best.pt` and `last.pt` in the same folder. Tune on validation only.

## November baseline

```bash
python -m vision.pipeline --image scan.jpg --detector detector_best.pt --classifier classifier_best.pt --out results/
```

The defaults (detector confidence 0.10, checkpoint threshold 0.44) do not reproduce the reported
baseline scores. That evaluation used a 0.01 proposal floor, the top 10 proposals, an exported
confidence of at least 0.05 and threshold 0.36: see
[the M3 results](../../docs/evidence/M3_RESULTS_AND_EVIDENCE.md).

## Reading the metrics

- Detector recall and mAP describe boxes. Classifier F1 and AUC describe crops. Whole-system F1
  describes mammograms. They are not interchangeable.
- A lesion that the detectors miss never reaches the classifier.
- Research prototype: no external validation and no clinical use.
