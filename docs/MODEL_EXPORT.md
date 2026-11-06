# Export and run the trained vision model

A trained model is stored in a checkpoint (.pt). Training updates learned weights; inference loads them to predict without training again.

## Files to preserve
- Detector: MyDrive/Ankh_Grad_Project/detector/yolov8s_baseline_v1/weights/best.pt
- Classifier: MyDrive/Ankh_Grad_Project/classifier/efficientnet_b4_baseline_v1/best.pt
- Matching vision Python source, requirements, environment snapshot, validation results and checkpoint hashes.
- last.pt is for resuming interrupted training. Use best.pt for inference. The classifier best.pt also contains the validation-selected threshold and input size.

Keep weights in Drive; do not commit weights or datasets to GitHub. Downloading a ZIP from Drive is sufficient for the first prototype. ONNX conversion is a later device-specific task, not required to have a trained model.

## Colab handoff
The notebook queues detector training, classifier training, validation charts, then evidence export. A completed.json marker prevents an already completed run from retraining. After a reset, mount Drive, restore source, run recovery imports, restore prepared images, then resume training; Kaggle download and image preparation can be skipped when the verified backup exists.
Notebook: https://colab.research.google.com/drive/1kUMBVHVUwW7908sYSQFzPERFxhz4u928

## Run predictions after export
From the exported folder containing vision/ and models/:
```bash
python -m pip install -r vision/requirements.txt
python vision/pipeline.py --image mammogram.jpg --detector models/detector_best.pt --classifier models/classifier_best.pt --out predictions
```
Use an original mammogram accepted by the loader, not an already enhanced classifier crop. The pipeline applies preprocessing itself. Output: annotated image and JSON predictions. The inference command must still be smoke-tested with the actual exported weights.

## Acceptance by Sunday, 8 November 2026
1. Both best checkpoints exist and reload successfully.
2. Validation metrics and representative successes/failures are reviewed.
3. Settings and model selection are frozen before final testing.
4. Evaluate detector, classifier on annotated crops, and combined pipeline separately. Report missed lesions, not only classification on detected lesions.
5. Save code version, dependency versions, split hash, checkpoint hashes, results and a runnable demo.

Training completion is not evidence of satisfactory performance. Prior test exposure in historical smoke runs must be disclosed; the revised test cohort is not a pristine external benchmark. No detection does not establish absence of cancer. Device and VCF integration remain separate milestones.
