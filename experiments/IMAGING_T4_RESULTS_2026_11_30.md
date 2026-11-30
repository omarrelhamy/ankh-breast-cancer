# ANKH imaging T4 results | November 30, 2026

## Executed training

Tesla T4, PyTorch 2.14.1+cu130, Ultralytics 8.4.203. Used the corrected development split with 405 annotated crops and 348 distinct mammograms. Kept the hidden holdout outside training, calibration and evaluation.

- P2 initialized the compatible strides from the frozen YOLO weights and added a stride-4 head. Six epochs used all 192 verified native training images, yielding 181 calcification-targeted patches, 190 mass-targeted patches and 87 hard-negative patches. The patch validation cohort contained 51 crops and 63 annotated lesions. The native source metadata lists all 1,873 geometry-eligible training series before the incomplete-image exclusion and patient-balanced sampling. The native metadata confirms source availability for the larger set. The staged archive covered 192 images.
- The single P2 corrective iteration continued from the first best checkpoint for three epochs. It added 57 unmatched high-confidence patches from the first P2 model over 64 balanced, hash-verified training mammograms. The added windows had at least 64 pixels of clearance from all recorded lesion boxes. This targets the false-positive burden seen in the pilot and cannot rule out unannotated lesions.
- B4 started from the frozen classifier and traversed all 2,375 eligible training crops for three epochs. AdamW used backbone/head learning rates 0.00002/0.0001. The first epoch trained from feature block 7 onward and the final two epochs trained from block 5 onward. The existing development early-stop rule terminated the run after three epochs. Epoch 1 had the highest F1 at the fixed 0.44 threshold.

## Matched detector pilot | 48 development mammograms

| Detector | F1 | AP50 | Precision | Recall | TP / FP / FN | Calcifications | Masses |
|---|---:|---:|---:|---:|---|---:|---:|
| Frozen YOLOv8s | 0.2211 | 0.1906 | 15.38% | 39.29% | 22 / 121 / 34 | 6/32 | 16/24 |
| P2 | 0.0755 | 0.0191 | 4.44% | 25.00% | 14 / 301 / 42 | 4/32 | 10/24 |
| P2 hard-negative continuation | 0.0741 | 0.0300 | 4.41% | 23.21% | 13 / 282 / 43 | 5/32 | 8/24 |

Overlapping native windows and the patch-trained model together produced 6.27 false-positive boxes per mammogram with the frozen cutoff, versus 2.52 for the original detector. Patch validation AP50 reached 0.14387, while whole-mammogram pilot AP50 was 0.01909. The extra hard negatives reduced the pilot's false positives by 19 and recovered one additional calcification, with two fewer masses. It did not improve localization F1. Neither P2 run passed the pilot gate. The strongest experimental candidate by pilot F1 was the first P2 checkpoint.

## Classifier | 405 development crops at the locked threshold

| Classifier | F1 | Precision | Malignant recall | AUC | TN / FP / FN / TP |
|---|---:|---:|---:|---:|---:|
| Frozen B4 | 0.7268 | 66.18% | 80.59% | 0.8350 | 165 / 70 / 33 / 137 |
| Staged B4, epoch 1 | 0.7169 | 64.19% | 81.18% | 0.8362 | 158 / 77 / 32 / 138 |

The candidate gained one malignant crop detection and seven benign false positives. Validation F1 fell to 0.7135 then 0.7024 following deeper unfreezing. Calcification F1 stayed at 0.6821 in the best epoch, and mass F1 fell from 0.7647 to 0.7453. Historical standalone ResNet-50 F1 was 0.7547 and the fixed B4/ResNet ensemble was 0.7578 on the same crops. Those are archived comparators. The original B4 remains the selected standalone classifier.

## Training evidence

- [Measured epoch curves](https://chatgpt.com/library?file_id=libfile_41d755b90a288191a6838e9ed097e60b&account_id=personal)
- [Original model checkpoints](https://drive.google.com/file/d/16Jk18_sOU9Xi5P6-xmqO92J3JUHh11gf/view)
- Selected candidate SHA-256 values. First P2 `f12bc092c55d67697acd1ea9728e2447ce11889b80c90035bd35cd91acce5deb`, corrective P2 `ce9e3b92cf68daa6de4292e57dec6b9ef364d2dcc6623b108dbba8d481759f48`, staged B4 `890c9423039e0a9865376da5807f84f7b6ba220514e427abfa37a8e3a1e4a21b`.
- Dataset attribution. Sawyer-Lee, Gimenez, Hoogi and Rubin (2016), CBIS-DDSM, DOI [10.7937/K9/TCIA.2016.7O02S9CY](https://doi.org/10.7937/K9/TCIA.2016.7O02S9CY), CC BY 3.0. The version-1 [awsaf49 JPEG conversion](https://www.kaggle.com/datasets/awsaf49/cbis-ddsm-breast-cancer-image-dataset) is CC BY-SA 3.0. The ANKH inputs use project-specific splits, annotations and crops.


## Detector and pipeline | All 348 corrected development mammograms

The fresh detector pass applies the same reporting threshold of 0.05, a limit of 10 proposals per mammogram, and an IoU match criterion of 0.50. AP uses the confidence-ranked proposals returned by each detector. The full comparison chose the first P2 by pilot localization F1.

| Detector | F1 | Precision | Recall | AP50 | AP50–95 | TP / FP / FN | Calcifications | Masses |
|---|---:|---:|---:|---:|---:|---|---|---|
| Fresh frozen YOLO | 0.2040 | 13.60% | 40.74% | 0.2306 | 0.0894 | 165 / 1048 / 240 | 42/197 (21.3%) | 123/208 (59.1%) |
| First P2 | 0.0794 | 4.71% | 25.19% | 0.0208 | 0.0059 | 102 / 2062 / 303 | 28/197 (14.2%) | 74/208 (35.6%) |

P2 found 7 of 23 calcifications with short sides below 16 pixels at the 1024 reference scale, compared with 2 of 23 for frozen YOLO. Across all sizes P2 localized 14 fewer calcifications and 49 fewer masses, and generated 1,014 additional false-positive boxes. [Matched counts by subtype and size band](results/ankh_t4_imaging_2026_11_30.json).

| Image-level pipeline | F1 | Malignant recall | Precision | TN / FP / FN / TP |
|---|---:|---:|---:|---|
| Frozen YOLO + frozen B4 | 0.6459 | 84.38% | 52.33% | 65 / 123 / 25 / 135 |
| Frozen YOLO + staged B4 | 0.6396 | 83.75% | 51.74% | 63 / 125 / 26 / 134 |
| P2 + frozen B4 | 0.6214 | 94.38% | 46.32% | 13 / 175 / 9 / 151 |
| P2 + staged B4 | 0.6227 | 94.38% | 46.46% | 14 / 174 / 9 / 151 |
| Patient-grouped full-image model | 0.6143 | 78.12% | 50.61% | 66 / 122 / 35 / 125 |
| Patient-grouped global/local fusion | 0.6612 | 76.25% | 58.37% | 101 / 87 / 38 / 122 |
| Patient-grouped additive rescue | 0.6429 | 84.38% | 51.92% | 63 / 125 / 25 / 135 |

Patient-grouped fusion used 192 verified training mammograms for full-image embeddings. Every reported development prediction came from an outer fold holding out its patient. The local branch entered the fusion at the locked 0.36 case cutoff. The highest observed F1 subject to at least the frozen malignant recall and at most the frozen false-positive count was **Frozen YOLO + frozen B4**, at **0.6459**. All three development targets remain unmet. Global/local fusion F1 rose to 0.6612 as false positives fell from 123 to 87. The fusion lost 15 previously detected malignant cases and recovered 2, reducing malignant recall from 84.38% to 76.25%. Additive rescue preserved malignant recall and added two false positives. The original model weights remain selected for the frozen pipeline.

[Actual paired mammogram predictions](https://chatgpt.com/library?file_id=libfile_b8071bbc6f108191b0a8834a7c516769&account_id=personal). The two examples show one recovered and one lost malignant case for the combined experimental model. Gold boxes are annotations and blue boxes are model outputs.

## Checkpoint access and reproduction

The [frozen model export](https://drive.google.com/file/d/16Jk18_sOU9Xi5P6-xmqO92J3JUHh11gf/view) contains the selected original YOLO and EfficientNet-B4 weights. Candidate weights and exact raw metrics were hash-verified in the [active Colab notebook](https://colab.research.google.com/drive/1kUMBVHVUwW7908sYSQFzPERFxhz4u928). Browser export of the candidate ZIP could not be verified. From the connected runtime, the saved download cell uses:

```python
from google.colab import files
files.download('/content/ankh-imaging-nov30/ANKH_Experimental_Checkpoints_Nov30.zip')
```

The corrective candidate is available separately at `/content/ankh-imaging-nov30/runs/p2_corrective/p2/weights/best.pt`. The T4 run directories also contain the epoch-level last checkpoints. Training used one corrective iteration on P2. The PR remains draft and unmerged. [Verified input archives and training commands](IMAGING_GPU_INPUT_RECOVERY_2026_11_30.md).
