# Project rules

Team: Omar Elhamy and Mohamed Rabie. Supervisor: Dr. Hisham Hussein. Client representative: Eng. Paula Kamel (Ankh Bio).

Read README.md and PROJECT_STATE.md before work. Explain changes in plain language. Keep changes small and reviewable.

- Run applicable tests and report actual outputs; disclose blocked checks.
- Never invent training runs, metrics, hours, approvals or clinical claims.
- Keep patients disjoint across train/validation/test and preserve a reproducible split manifest.
- Tune only on validation data. The final M3 holdout was evaluated once; do not rerun it or tune on its results.
- Keep pipeline.py schema_version 1.0 stable unless a documented migration is authorized.
- Never commit data, model weights, credentials or patient information.
- Use Colab for full GPU runs; save resumable checkpoints outside ephemeral storage.
- Update project state and experiment records after meaningful work.
- Genomic findings do not by themselves confirm breast cancer subtype. Unpaired/synthetic integration tests are not clinical validation.

Tests: python -m pytest -q vision/tests
Syntax: python -m compileall -q vision
