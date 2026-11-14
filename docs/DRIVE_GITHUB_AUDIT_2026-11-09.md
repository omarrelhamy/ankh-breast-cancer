> Historical audit from 9 November 2026. Later M2 QA, M3 experiments, the completed holdout and the merged PR are recorded in the [current artifact index](README.md) and [execution state](EXECUTION_STATE.md). Pending items below describe the audit date.

# Colab, Drive and GitHub audit — 9 November 2026

The **saved Colab notebook and Drive experiment files are the reference for what was actually executed**. At the time of this audit, GitHub `main` contained an older version of the vision pipeline. This is a research prototype, not a completed or clinically validated system.

## Evidence recovered

- **Notebook:** `Grad Proj - Clean Restart` in the original Colab Notebooks folder. Its saved outputs show the latest workflow, not just proposed commands.
- **Dataset:** Kaggle JPEG CBIS-DDSM. Source audit: 3,568 rows, 1,566 unique patients, **31 patient IDs shared by the original official train and test lists**. Colab applied a **test-priority** policy, reassigning 83 source-training rows. Its subsequent assertions found no patient spanning the cleaned train/val/test splits.
- **Prepared data:** 3,103 mammograms, 3,567 lesions. Actual cleaned lesion counts: **train 1,400 benign / 975 malignant; val 235 / 170; test 475 / 312**. Source preparation skipped one mask and resized 80 masks; annotation-quality review remains important.
- **Manifest SHA-256:** `c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925`.
- **Tests:** nine tests passed in the saved Colab notebook using the **Drive `vision_pipeline_restart.zip`** code. The earlier GitHub CI passed **four** tests against an older version of `main`. These are not equivalent.
- **Detector:** YOLOv8s, 50 epochs, 1024 image size, batch 8, seeded 42, checkpoint and log saved. Drive `results.csv` shows **last-epoch validation mAP@0.5 0.30094 and recall 0.29630**. Older project notes had the pair roughly reversed. The **best.pt** model must be assessed separately; a last-epoch value is not necessarily the best-checkpoint value.
- **Classifier:** ImageNet-pretrained EfficientNet-B4, focal loss, batch 16, learning rate 0.0001, gamma 2.0, initial backbone freeze 2 epochs; maximum 30 epochs, early-stopping patience 8, stopped at 17, best at 9. Saved **validation** F1 0.726790, precision 0.661836, recall 0.805882, AUC 0.835019, threshold 0.44 (235 benign and 170 malignant validation examples). **Test evaluation was disabled** in the saved run.
- **Model checkpoints:** both models' `best.pt` and other run artifacts are in Drive. `reports/baseline_v1/training_summary.json` records model sizes, locations and SHA-256 hashes. Colab's saved export-reload cell reports successful ZIP integrity, checkpoint hash checking, patient isolation and **both model reloads**.
- **Final test/end-to-end:** notebook has a cell intended to select the detector confidence on validation and then evaluate test once, but **that cell has no saved output**. There is no confirmed completed end-to-end test or final test metric. YOLO's validation-batch prediction images are not equivalent to a verified full YOLO→EfficientNet inference report.

## Discrepancies to resolve

1. `vision/prepare_data.py` on GitHub `main` still uses the older split procedure; it lacks the audited global patient-overlap correction present in the Drive code archive.
2. `vision/train_detector.py` and `vision/train_classifier.py` on `main` automatically evaluate the test split. The code actually used from Drive has opt-in `--evaluate-test`, resume support and validation-only training selection.
3. GitHub README/PROJECT_STATE/ROADMAP call the data split audit and model checkpoint recovery pending; **those checks/artifacts now exist in Drive**, subject to complete downstream validation.
4. Older results summarize YOLO as **mAP 0.296 / recall 0.301**, but the saved `results.csv` **epoch 50** reads **mAP 0.30094 / recall 0.29630**. Identify the evaluated checkpoint/split before making a best-model performance claim.
5. Previous lesion split counts (train 2,475, val 388, test 704) belong to a **prior preparation**, not the cleaned training run. Use **2,375 / 405 / 787** for the current completed run.
6. Several old sprint reports describe the end-to-end vision system as already validated or genetic training as underway. These are **not supported** by the latest execution evidence. Current `pipeline.py` is implemented but end-to-end performance is unverified. Genomic parser, combiner and dashboard remain unimplemented.
7. The Colab notebook points to exact paths directly under `MyDrive/Ankh_Grad_Project` for `detector/`, `classifier/`, `audit/`, `reports/`, `exports/`, `vision_pipeline_restart.zip`, `prepared_data_clean_v1.zip` and logs. These runtime paths **must remain unchanged** during Drive cleanup. They were restored to the project root on 9 Nov after an organizational move.

## Deliverables status

| Deliverable | Current evidence | Status |
| --- | --- | --- |
| Milestone 1 literature and CV research | Consolidated research PDF/DOCX prepared outside GitHub; original Sprint 1 docs in Drive | Completed officially, consolidated submission available separately |
| Sprint 1 dataset selection | CBIS-DDSM and TCGA-BRCA research and documented pairing limitation | Documented |
| Milestone 2 image preparation | Clean dataset backup, audit JSON, sample visual review, manifest | Substantially completed on imaging; genomic data access and quality review pending |
| Milestone 3 initial model training | Saved logs, checkpoint files, curves, metrics, ZIP export and reload test | Baseline training evidenced, final evaluation pending |
| Sprint 1 sample output task | YOLO validation-batch predictions exist; genuine combined-model mammogram→JSON + annotated output not yet confirmed | Partially demonstrated |
| Genomic VCF/MAF reader, fusion, dashboard | Planned architecture only | Not implemented |

## Next work

1. Reconcile and test the Drive pipeline code against a fresh GitHub branch, review and merge; do not overwrite `main` blindly.
2. Visually review the 80 resized-mask cases and verify final per-patient and per-image manifest integrity.
3. Use the saved exported checkpoints to produce real mammogram→lesion boxes→classification→JSON+annotated image evidence.
4. Select inference settings on validation, run the final holdout **once**, and document detector, classifier and end-to-end metrics separately.
5. Investigate TCGA-BRCA MAF/VCF access and define genomic interpretation scope with the supervisor, then implement the reader, combiner and dashboard.

**Drive:** https://drive.google.com/drive/folders/1C3_0QRCaf-Ko4q_gne2PnN4_OyaK33PN  
**Meeting evidence:** https://drive.google.com/drive/folders/1e8f5YR-FV3EhukOrtxReWvID7l0Q9J7_  
**Colab notebook:** https://colab.research.google.com/drive/1kUMBVHVUwW7908sYSQFzPERFxhz4u928


## PR #9 follow-up

The PR snapshot and restart archive originally differed in two training scripts. The detector difference
was a comment. The classifier difference was an extra loader expression referencing an undefined test
dataset. The repaired entry point starts from the archive's two-loader code. Preprocessing keeps the
historical split seed, policy, CLAHE, crop padding and detector resizing, with stronger checks for ambiguous
images and stale files. The new notebook uses GitHub checkout for code and the original Drive paths for
data and model artifacts. Both best checkpoint hashes were independently rechecked.
