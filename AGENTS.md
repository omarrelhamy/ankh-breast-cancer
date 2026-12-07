# Project rules

Team: Omar Elhamy and Mohamed Rabie. Supervisor: Dr. Hisham Hussein. Client representative: Eng. Paula Kamel (Ankh Bio).

Read README.md and experiments/runs.csv before work. Explain changes in plain language. Keep changes small and reviewable.

- Run applicable tests and report actual outputs; disclose blocked checks.
- Never invent training runs, metrics, hours, approvals or clinical claims.
- Keep patients disjoint across train/validation/test and preserve a reproducible split manifest.
- Tune only on the 348 validation mammograms. The test set was opened once for M3; it is opened once more only in Phase 5 of the imaging brief, after the new system is frozen. Never tune on test results.
- Change one thing per run and log every run as one row in experiments/runs.csv. No new dated report files.
- Keep pipeline.py schema_version 1.0 stable unless a documented migration is authorized.
- Never commit data, model weights, credentials or patient information.
- Use Kaggle or Colab for GPU runs; save resumable checkpoints outside ephemeral storage.
- Update README results and runs.csv after meaningful work.
- Genomic findings do not by themselves confirm breast cancer subtype. Unpaired/synthetic integration tests are not clinical validation.

Tests (PYTHONPATH=src): python -m pytest -q tests/vision
Syntax: python -m compileall -q src
