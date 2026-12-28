# Runtime and experiment configuration

- [Selected imaging release](imaging-release.example.json): pinned original YOLOv8s/B4 hashes and selected inference settings. `scripts.supervisor_demo prepare` resolves actual local paths and verifies both files before the demo starts. Improved releases can replace this operator configuration after independent verification; no training source is changed.
- [Generic imaging CLI](inference.toml), [validation-only CLI](validation.toml), [preparation inspection](prepare-inspect.toml): original imaging-branch configurations, retained unchanged.
- [Historical preregistered experiments](experiments/): retained for reproducibility; do not execute for the meeting.

Generic `configs/inference.toml` defaults are not the selected 0.36 pipeline release.
The dashboard release uses a 0.01 proposal floor, rounded exported confidence >=0.05,
10 proposals, 0.10 crop margin and 1024 detector input. The 0.44 B4 threshold is
for annotated-crop evaluation, a different endpoint. No holdout rerun is needed.

Never commit local paths containing patient identities, uploaded files, checkpoints or credentials.
