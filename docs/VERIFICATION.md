# Setup verification — 6 November 2026

- Source commit: `957a1dabe3fe66cbaf1c7d9562991f74cf92ba69`
- [GitHub Actions run](https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/42236194433): completed successfully.
- `python -m compileall -q vision`: passed.
- `python -m pytest -q vision/tests`: **4 passed in 2.40s**.
- Environment observed in run logs: Python 3.11.18; torch 2.15.0+cpu; torchvision 0.29.2+cpu; numpy 2.4.6; pandas 3.1.1; opencv-python-headless 5.0.0.93; Pillow 13.0.0; pytest 9.2.0.

These tests exercise synthetic data conversion, crop padding and focal loss. They do not establish real-data annotation quality, patient separation in the actual dataset, detector/classifier performance, checkpoint resume behavior or clinical validity. GPU training dependencies and a full training environment remain to be validated.

## Guided local verification — 6 November 2026

- Audited source commit: `d6b3ad9ba2a7780308620398c7fffe78f71e8bc5`.
- Reused the installed `.venv` (Python 3.11.17); `uv pip check` reported 52 compatible packages.
- `python -m compileall -q vision`: exit 0, no output.
- `python -m pytest -v vision/tests`: all four tests passed, none skipped, in 1.89s.
- Separate temporary synthetic reproduction: generated the existing 20-patient fixture, changed one official test row's patient ID to `P_00000` (already in official train), and ran preparation. Exit 0; the output manifest assigned `P_00000` to both `train` and `test`. Temporary files were removed.
- Splitting uses patient IDs for train/validation selection but preserves official test rows independently (`vision/prepare_data.py:135`). It does not reject cross-source patient overlap. Grouped images also inherit the first row's split (`vision/prepare_data.py:164`).
- Mask selection accepts the first candidate matching mammogram dimensions, or a sufficiently large candidate from the mask column resized to full size (`vision/prepare_data.py:75`). Dimensions alone do not establish that an image is an ROI mask. The existing fixture does not test ambiguous full-size candidates or the resize fallback.
- Shared grayscale loading, CLAHE and default crop padding agree. Training classifier crops are JPEG-encoded; inference crops stay in memory. Detector preparation caps image size at 1536 before JPEG encoding, whereas inference sends the full enhanced image to YOLO. Shared transforms therefore do not imply identical input pixels.
- Next smallest recommended fix: reject patients occurring in both official train and test before writing outputs; add a regression fixture with that overlap and require a clear nonzero failure. Keep the existing disjoint fixture passing and compare repeated same-seed manifests.

No model behavior, source tests, or dependency declarations were changed. No training, real-data verification, trained-checkpoint inference, or push was performed. This was a verification exercise, not a model experiment.

## Patient-split safeguard — 6 November 2026

- Preparation now checks patient IDs across all loaded official train/test CSVs and stops with the unique overlap count and sorted affected IDs. It does not remove or reassign patients.
- After split assignment, preparation also rejects any mammogram series UID whose rows disagree on split. Both checks run before creating output directories or writing files, and before applying `--limit`.
- Preserved the existing disjoint-data test. Added subprocess regression tests for cross-source patient overlap (new output and existing manifest), conflicting train/test and train/validation image groups, and byte-identical manifests from two same-seed preparations.
- `python -m compileall -q vision`: passed.
- `python -m pytest -v`: **9 passed in 4.40s**, none skipped (complete discovered suite).
- The earlier leakage reproduction above describes the pre-fix behavior. Current regression tests require that case to fail before output creation.
- Verification uses synthetic fixtures only. Model behavior, preprocessing, dependency declarations and inference schema remain unchanged; no training or real-data validation was performed.
