# Frozen patient split

`cbis_ddsm_split_manifest.csv` is the patient-level train/val/test split of CBIS-DDSM used
by every model since November 2026 (sha256
`c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925`).

| Split | Patients | Mammograms | Lesion rows |
| --- | --- | --- | --- |
| train | 1034 | 2039 | see file |
| val | 183 | 355 | see file |
| test | 349 | 709 | see file |

One row per lesion: `split, image_uid, patient_id, label, abnormality_type, x1, y1, x2, y2, W, H`.
Patient IDs and image UIDs are the public, de-identified CBIS-DDSM identifiers (TCIA,
CC BY 3.0); no other patient information is stored. Phase 1 (`experiments/kaggle/phase1.sh`)
reads this file and stops if its hash differs. Validation and test mammogram counts used
for scoring (348 and 676) are lower because byte-identical images are merged at evaluation
(`vision.detector_eval`).
Never edit this file: any change breaks comparability with every reported result.
