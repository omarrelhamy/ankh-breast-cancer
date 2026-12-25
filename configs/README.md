# Configuration

- [imaging-release.json](imaging-release.json): the final system (`imaging-v1.0`), with the path
  and SHA-256 of each checkpoint. The dashboard and `vision.download_weights` read it.
- [imaging-release.example.json](imaging-release.example.json): the November two-model baseline
  (threshold 0.36, 0.01 proposal floor, exported confidence >= 0.05, 10 proposals, 0.10 crop
  margin, 1024 px detector input).
- [splits/](splits/): the frozen patient split.
- [inference.toml](inference.toml), [validation.toml](validation.toml),
  [prepare-inspect.toml](prepare-inspect.toml): command-line settings of the baseline. The 0.44
  threshold applies to annotated crops, not whole mammograms.
- [experiments/](experiments/): settings of finished November experiments.

Never commit local paths containing patient identities, uploaded files, checkpoints or credentials.
