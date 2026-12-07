# Experiment navigation — current selected release

The [November 28 optimization](FINAL_IMAGING_OPTIMIZATION_2026_11_28.md) and
[final freeze](results/final_imaging_freeze_2026_11_28.json) retain original
YOLOv8s/B4. KNN and cached-postprocessing candidates were rejected. The standalone
ResNet crop reference is a different endpoint. Source code, preregistrations,
failed trials and evidence remain available; none was deleted merely to tidy the
meeting view. [Branch/PR audit](../docs/CONSOLIDATION_AUDIT_2026-11-28.json).

No experiments need to run for the demonstration. Use the
[selected runtime configuration](../configs/imaging-release.example.json).

## Preserved original experiment register

# Imaging experiment register

The completed sequence is recorded in [runs.csv](runs.csv). All metrics come from existing saved artifacts; no experiment was run during repository handoff. `metrics_path` may identify validation or final holdout evidence; the status column distinguishes them. Paths are relative to `/content/drive/MyDrive/Ankh_Grad_Project`. Blank fields mean that a dedicated Git commit or environment file was not established for that historical run; no value has been inferred.

| Record | Outcome |
| --- | --- |
| Original YOLOv8s | Selected; saved best weights retained |
| Original EfficientNet-B4 | Selected; saved best weights retained |
| Five-epoch detector fine-tuning trial | Rejected: validation mAP50 .2956 to .2946 and fixed calibrated pipeline F1 .6449 to .6000 |
| ResNet-50, one 18-epoch run | Archived: crop validation F1 .7547, but matched pipeline F1 .6313 versus EfficientNet .6302 did not meet the documented promotion rule |
| Frozen original-pipeline holdout | Complete once: detector mAP50 .2722, crop classifier F1 .6809, mammogram pipeline F1 .6284 |

Use the [artifact index](../docs/README.md) for original logs, settings, figures, comparisons and selection records. The historical full-resolution pipeline and cached-proposal comparator use distinct crop protocols; their scores are not interchangeable. Threshold/model selection used validation only. The completed holdout must not become a tuning set.

## Task 3 development preparation

[Diagnosis/protocol](../docs/TASK3A_DIAGNOSIS_AND_3B_PROTOCOL.md),
[commands/learning](../docs/TASK3_LEARNING_HANDOFF.md), and
[verification](TASK3_VERIFICATION.md) describe the prepared zero-training tiled
inference experiment. Its status is prepared, not executed; do not interpret its
configuration or synthetic tests as new model-performance evidence.
