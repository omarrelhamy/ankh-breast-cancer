# Task 3A / 3B actual verification

2026-11-15. Branch `experiment/3b-tiled-validation`, based on PR #10 head
`ab2b675284baba1a9cba6360c17f5fad6b490006`; latest main verified at
`ef97416a9c1996c5281fdfc3a4979f12f69b1b6b`.
PR #10 open/unmerged; no submitted reviews; Linux/Windows CI SUCCESS. No merges made.

## Executed

- Inspected source modules, training/preprocessing configurations, tests, notebook
  provenance, repository metrics and Drive artifact indexes.
- Read Drive classifier training log/settings, detector settings, training summary,
  screened M2 QA, validation summary/error analysis, saved crop predictions,
  comparative report, rejected detector comparison, localization breakdown and
  aggregate historical holdout results. Viewed the saved comparison confusion/ROC/PR
  chart. The exact Paula .89 paper remains unidentified after asking the user.
- Saved B4 validation probability replay:405rows, binary malignant F1
  **.726790450928382**, AUC **.8350187734668335**, TN165/FP70/FN33/TP137 at.44;
  calc F1 **.6820809248554913**, mass F1 **.7647058823529411**. Saved aggregate
  values exactly reproduced; no model was run. Brier/ECE computed descriptively.
  Aggregate replay values and input SHA256 are in `task3a_evidence.json`; identifiers
  and prediction rows remain outside Git.
- `uv lock` and `uv sync --locked`: success,119resolved packages, no dependency
  changes. Only the project entry-point installation was refreshed. Lock unchanged.
- First expanded suite: **21 passed,1warning in29.36s**. The warning came from
  computing a PR curve for a synthetic all-negative case; single-class handling was
  corrected to return no ranking curve/AUC for that case.
- Final expanded suite: **23 passed in23.06s**, no warnings. Existing14tests remain
  intact; nine new tests cover window coverage, coordinate offsets/global NMS, small
  image behavior, pass-budget stop, one-to-one matching, threshold boundary,
  manifest hash/leakage rejection, output/identity guards, fake-model paired execution,
  exact resume reuse, partial output, preflight and saved-probability replay.
- `uv run --locked python -m compileall -q vision`: success.
- New installed experiment command `--help`: success, default preflight.
- `uv run --locked python -m vision.experiment_metrics ...` replay command: success
  against the saved Drive CSV. Existing output cannot be overwritten.
- `uv lock --check`: success,119packages. `git diff --check`: clean.

## Not executed / limitations

No GPU, expensive training, inference with real checkpoints, dataset rebuilding,
historical holdout rerun, threshold fitting, subsequent experiment or automatic
promotion occurred. No historical pipeline/model/trainer source or checkpoint
was changed. Aggregate historical holdout records were read only for verification;
selection uses development evidence.

Actual local raw data/checkpoints/manifest are absent, so real-artifact preflight,
raw-image pass counts, CUDA memory/latency, model determinism and improvement are
**unverified**. Synthetic fake models establish software wiring, not mammography
accuracy. This session did not re-adjudicate raw lesion imagery or obtain clinical
annotation review. Windows and CUDA tests for this experiment are not claimed from
local Linux CPU tests; CI will run the source suite after push. PR #10's earlier
cross-platform success does not prove this new experiment's Windows/GPU behavior.

The0.25–1GPU-hour estimate is an extrapolation, not measured execution or a spending
commitment. There is no training command/checkpoint for an inference-only experiment;
resumption uses atomic paired prediction caches in private run folders.

See [preregistered protocol](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/TASK3A_DIAGNOSIS_AND_3B_PROTOCOL.md) and
[learning handoff/commands](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/TASK3_LEARNING_HANDOFF.md).
