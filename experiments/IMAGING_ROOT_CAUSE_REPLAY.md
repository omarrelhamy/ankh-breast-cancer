# Imaging root-cause replay | November 30, 2026

On 348 corrected development mammograms, 66 of the 135 baseline malignant true positives had no retained proposal matched to an annotated malignant lesion at IoU ≥0.50. The pipeline can therefore predict the correct case label with insufficient lesion localization. Reclassifying every retained proposal perfectly under this matching rule yields 43.75% case recall. The current proposal set cannot reach the requested 84.38% recall using only correctly localized malignant lesions.

| Configuration | Accuracy | Precision | Recall | F1 | ROC AUC | TN / FP / FN / TP |
|---|---:|---:|---:|---:|---:|---|
| Original YOLO + B4 | .5747 | .5233 | .8438 | .6459 | .7115 | 65 / 123 / 25 / 135 |
| Prepared annotation crops + frozen B4 | .6379 | .5630 | .9500 | .7070 | .8197 | 70 / 118 / 8 / 152 |
| YOLO + matched pathology oracle | .7414 | 1.0000 | .4375 | .6087 | .7188 | 188 / 0 / 90 / 70 |
| Patient-grouped confidence weighting | .5747 | .5233 | .8438 | .6459 | .7115 | 65 / 123 / 25 / 135 |

The replay used all 405 cached annotated crop scores and canonicalized their original image IDs against the corrected manifest. All three comparisons use mammogram-level truth. Both B4 comparisons use maximum probability and the frozen case cutoff of .36. YOLO proposals use confidence ≥.05. The oracle greedily matches confidence-ranked proposals to distinct annotations at IoU ≥.50. Its output is binary. Unmatched proposals include partial overlaps and duplicates. Categories describe the inference path and do not establish the absence of disease outside annotations.

Of 123 benign false positives, 86 had only unmatched proposals above cutoff, 10 had only matched benign proposals above cutoff, and 27 had both. Of 25 malignant misses, 24 lacked a matched malignant proposal and one had a matched malignant proposal below cutoff. The annotated-crop comparison changes both crop placement and proposal composition. It cannot isolate padding or pixel preprocessing from those changes. Even using annotated crops, 118 benign mammograms crossed the case cutoff. The standalone crop F1 of .7268 uses a different unit and cutoff.

Five patient-grouped folds tested 40 detector-confidence penalty and cutoff combinations with training-fold recall and false-positive constraints. The selected predictions reproduced baseline. The original checkpoints remain selected. Prior GPU trials measured .0794 localization F1 for P2 and .7169 crop F1 for staged B4. No new weights were trained in this replay.

The original find_mask in vision/prepare_data.py accepts the first dimension-matched image from either candidate series and can resize the largest mask-column candidate when its area exceeds half of the mammogram. Neither rule authenticates mask identity or registration. The number of affected training labels remains unknown. Do not treat these code paths as proof that individual boxes are incorrect. Source-instance evidence is needed before changing frozen training labels.

[Reproduction notebook](../notebooks/imaging_root_cause_replay.ipynb) · [Metrics](results/imaging_root_cause_replay.json) · [GPU inputs, extraction and resume](IMAGING_GPU_INPUT_RECOVERY_2026_11_30.md) · [Prior GPU results and real mammogram examples](IMAGING_T4_RESULTS_2026_11_30.md)
