# Experiments

**[runs.csv](runs.csv) is the experiment log.** One row per run: date, commit, what
changed, validation metrics (whole-system F1, recall and ROC AUC first), checkpoint
location, and the decision (kept, rejected or not run). A run that failed or was
not finished is logged as such. Do not add new dated report files.

Rules for every new run:

1. Keep the existing patient split; `src/vision/baseline.py` audits must pass.
2. Tune on the 348 validation mammograms only. The test set is opened once, at the end.
3. Change one thing per run and compare against the current best on the same images.
4. Store checkpoints on Google Drive, saved every epoch, and record the path.

| Path | Contents |
| --- | --- |
| `runs.csv` | Current log, back-filled with every experiment run before 7 Dec 2026 |
| `runs_legacy_register.csv` | Original register with dataset hashes and Drive metric paths |
| `scripts/` | One-off experiment scripts kept for reproducibility |
| `kaggle/` | One shell script per phase of the final system (`phase1.sh` … `phase5.sh`) |
| `results/` | Aggregate JSON results from past experiments |
| `*.md`, `*.json` | Past experiment records, kept unchanged as history |

Commits in `runs.csv` after 14 Nov 2026 are on the closed PR #21 branch
`audit/imaging-sprint-2026-11-22`, which is kept for history.
