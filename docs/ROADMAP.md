# Roadmap

## M1 — Reproducible vision baseline
- Audit source patient overlap, duplicate images, labels and masks.
- Enforce disjoint splits and save hashed manifest.
- Separate final evaluation; add training resume and environment recording.
- Run baseline training and export annotated examples and metrics.
Acceptance: reproducible run record, test evidence, documented limitations.

## M2 — Controlled improvement
- Inspect missed lesions and false malignancy predictions.
- Compare one change at a time on validation data.
- Evaluate detector, classifier on annotated crops, and full predicted-crop pipeline separately.
Acceptance: comparison table and justified selected configuration.

## M3 — Genomics and integration
- Verify public mutation data access and annotation provenance.
- Build parser, rules and structured report with integration tests.
Acceptance: clearly labelled simulated profiles and traceable findings.

## M4 — Demonstration and handover
- Build dashboard and container packaging.
- Final assessment, limitations, sprint evidence and reproducible instructions.
Acceptance: runnable demonstration and reviewable deliverables.
