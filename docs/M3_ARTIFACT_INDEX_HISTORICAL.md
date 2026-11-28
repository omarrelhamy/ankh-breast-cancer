# Historical M3 artifact links — preserved from the November 14 index

Current status is in [the repository overview](../README.md). Old pending/future
statements below are historical and do not supersede the current delivery record.

# ANKH — Repository handoff and artifact navigation

**Status: 14 November 2026.** M3 imaging technical evaluation is complete. Original YOLOv8s and EfficientNet-B4 remain selected; ResNet-50 is an archived comparison. The independent project holdout was evaluated once. No further training, threshold selection or holdout execution is part of this handoff.

## Read in this order

[Project overview](../README.md) → [deliverable register](DELIVERABLES.md) → [M3 results](M3_RESULTS_AND_EVIDENCE.md) → [execution state and hashes](EXECUTION_STATE.md).
[Repository verification](VERIFICATION.md) records source checks and PR reconciliation.

## Milestones and experiment history

| Work | Repository record | Verified artifacts |
| --- | --- | --- |
| Sprint 1 research and dataset selection | [Original DOCX](sprint-01/research_report.docx), [original PDF](sprint-01/sprint_report.pdf), [scope note](MILESTONE1_RESEARCH_SUMMARY.md) | Historical research files are committed; they are not the final M3 report |
| M2 imaging engineering QA | [QA source](../vision/imaging_qa.py) | [Screened report](https://drive.google.com/file/d/1r3eOtcR0ycdfpBM66r7e0C34Apv0qT8B/view?usp=drivesdk); [80-case review](https://drive.google.com/file/d/1Ien9xlHvsbimum5ysZFHlFG6pVRWbnIq/view?usp=drivesdk); [19 resolved gray-level flags](https://drive.google.com/file/d/1Hg4RoqiB3QVzVQ-NY5pHPjG9n3uYOhVB/view?usp=drivesdk) |
| M2 annotation contact sheets | [QA and scope](DELIVERABLES.md) | [Sheet 1](https://drive.google.com/file/d/1IBSdp_pVyJ5o0S4yy61tKagg6UqBJndQ/view?usp=drivesdk) · [Sheet 2](https://drive.google.com/file/d/1o8V2V0NrGLBChd5Rn18Yy3wpFWu0iK44/view?usp=drivesdk) · [Sheet 3](https://drive.google.com/file/d/1Y9mBggA7XNUc5U3G4sFbjzfZSexuEFZj/view?usp=drivesdk) · [Sheet 4](https://drive.google.com/file/d/1GMPABOISZjdKWhnpkMT0wr5F_QHoUGOs/view?usp=drivesdk) |
| Original trained baselines | [Vision methods](../vision/README.md) | [Training summary](https://drive.google.com/file/d/1pqGb33fYSFwHXSylB9gXPHQWPvv3nMJo/view?usp=drivesdk); [classifier log](https://drive.google.com/file/d/1QKxgeVypeXP2sJ-9_Ba2QT5eUQ49HkCE/view?usp=drivesdk); [detector log](https://drive.google.com/file/d/1yUCfoVbfSHDvwbyNjpgUKceai8jJrUj3/view?usp=drivesdk) |
| Original M3 validation | [Results and protocol distinctions](M3_RESULTS_AND_EVIDENCE.md) | [Validation folder](https://drive.google.com/drive/folders/1a_k-GKRXwqW-2XP7DJmu4gc03pH2fjop) |
| Rejected five-epoch detector trial | [Experiment register](../experiments/README.md) | [Trial report](https://drive.google.com/file/d/1oduPCcEbq-QKINEi-Ys05oeZmYc2eFWl/view?usp=drivesdk); [matched comparison](https://drive.google.com/file/d/1X6bwPcOmaf2sPKnahbNuJIXmY3lwi5Ys/view?usp=drivesdk); [original retained](https://drive.google.com/file/d/1JkNmz7OyTqyR4DHEvso3QB5CrEvZCfb3/view?usp=drivesdk) |
| Archived ResNet-50 comparison | [Literature and recorded methods](M3_COMPARATIVE_RESEARCH.md) | [Comparative technical report](https://drive.google.com/file/d/1ttwC0musI1yBX7ba9bTqFB8Ar_NjO_J_/view?usp=drivesdk); [training artifacts](https://drive.google.com/drive/folders/1fJlBr7yCW6xC4yNnZDVxzYHy5lqO104p) |
| Frozen final holdout | [Final results](M3_RESULTS_AND_EVIDENCE.md) | [Technical results](https://drive.google.com/file/d/1RMUtc6JLcYfwT6tepJkKZpKEbz4I4dnk/view?usp=drivesdk); [machine-readable metrics](https://drive.google.com/file/d/1_hR8NGw6Uwr_mYbcYxRh3iSolI5rHs3T/view?usp=drivesdk) |
| Executed final protocol | [Frozen settings and hashes](EXECUTION_STATE.md) | [Executed evaluator](https://drive.google.com/file/d/1dpXnsHh1uBlljFSE6BX7VRY1-E1lVZ_d/view?usp=drivesdk); [saved-output verifier](https://drive.google.com/file/d/1y44qZAfQ1vNkQ-WBaefpivjpmEMa_oM1/view?usp=drivesdk); [environment](https://drive.google.com/file/d/1MttKqBxwgQMefhQ7fz-YOpPQYPsd_5fA/view?usp=drivesdk) |

The earlier automated QA report retains its original pending-review state. Use the **screened** report above for the completed engineering review. Screening is not radiologist or supervisor approval. Historical validation scripts and experiment reports retain their original next-action text; the current status is in [EXECUTION_STATE.md](EXECUTION_STATE.md).

## Figures, examples and predictions

| Item | Verified location |
| --- | --- |
| Holdout classifier confusion matrix, ROC and PR | [Classifier figures](https://drive.google.com/file/d/1fbDTbh9xLMaMWGAm2wZRKb-WywdyW-Qr/view?usp=drivesdk) |
| Holdout mammogram pipeline confusion matrix, ROC and PR | [Pipeline figures](https://drive.google.com/file/d/1C4QE6EKr6yRIVSCySpka-mprIDKzclde/view?usp=drivesdk) |
| Fixed-threshold detector confusion counts | [Fixed detector figure](https://drive.google.com/file/d/1yBV_TSFEodZ3wenE9-7uyhIeC69taoGr/view?usp=drivesdk); [metrics](https://drive.google.com/file/d/1JVw-PeK4I-8kLxuVknG3wjWfwfVdzalF/view?usp=drivesdk) |
| Detector AP / native diagnostic curves | [Detector evaluation folder](https://drive.google.com/drive/folders/1rc_-lQlBkx695uyiby3T_2X5rD1Wpagp); optimized native P/R are not the frozen operating point |
| Twelve annotated heldout examples | [Examples folder](https://drive.google.com/drive/folders/1fNn2dZketpBLkNtO7Mf2rt4YYz2XCMfp); [contact sheet](https://drive.google.com/file/d/1ROVP3W7lQloAjH4viNwfPUS6Keb9VPVl/view?usp=drivesdk) |
| 709 image prediction JSON files | [Predictions folder](https://drive.google.com/drive/folders/1yXEI37Cpi2AViOCNiIL6RCHiuOb3UeU3); [summary](https://drive.google.com/file/d/17fMRz1EceEWzyYIanjcSZsoCvaqypa7U/view?usp=drivesdk) |
| Archived classifier comparison figures | [Crop confusion/ROC/PR](https://drive.google.com/file/d/1FeX8eyrl4BwCeBMOMjJRUCkM_BOgXh3u/view?usp=drivesdk); [training curves](https://drive.google.com/file/d/1166IQDinaZ7TNaNmxJsedH0EiqAX_6m7/view?usp=drivesdk); [pipeline/subtype comparison](https://drive.google.com/file/d/1yDgIqzv10RWFmXnc5TCjxa2gnPBGZCH9/view?usp=drivesdk) |

## Checkpoints and provenance

| Record | Verified location |
| --- | --- |
| Selected original YOLOv8s weights | [best.pt](https://drive.google.com/file/d/1er7jkR90NgNCNb4Iwg5E6JnPQRiJJZVs/view?usp=drivesdk); [historical configuration](https://drive.google.com/file/d/1srnoHW5ROsFzyg094Gb84D4IyBfZbjde/view?usp=drivesdk) |
| Selected original EfficientNet-B4 weights | [best.pt](https://drive.google.com/file/d/1qBZO6rjuqfDOYh_r6zF47qlXQ1P6NP4S/view?usp=drivesdk); [historical configuration](https://drive.google.com/file/d/1JszbyRZJv3bgd7p0CAly5ROW3h06KfmG/view?usp=drivesdk) |
| Archived ResNet best/last weights and hashes | [Comparison folder](https://drive.google.com/drive/folders/1fJlBr7yCW6xC4yNnZDVxzYHy5lqO104p); [checkpoint hashes](https://drive.google.com/file/d/1elajKT-ZjbtZe56YRm9akiCWNuL3nsQt/view?usp=drivesdk) |
| Patient split and manifest identity | [Split audit](https://drive.google.com/file/d/1Cf50G5bv3Bnu5bwOZzpU1FeJeQUEA-cr/view?usp=drivesdk); [training provenance](https://drive.google.com/file/d/1cAO7Q7Mtny9UmXgE0vttL902W8jSByE8/view?usp=drivesdk) |
| Frozen evaluation configuration | [Configuration](https://drive.google.com/file/d/1iFqlHtrgjD2xf3jTNpr6LNf9dC050S8R/view?usp=drivesdk); [pre-holdout attestation](https://drive.google.com/file/d/1p_w75bdwt2rP9MCHhjZ2harwcjV9en0q/view?usp=drivesdk) |
| Single-run execution and result integrity | [Execution claim](https://drive.google.com/file/d/1hulTo4IozwfJS33l4r7YpWKevSDHwAji/view?usp=drivesdk); [closure verification](https://drive.google.com/file/d/107sqQ94RKEeQ1MG4v8RFHCCLy1osjeeJ/view?usp=drivesdk); [artifact hashes](https://drive.google.com/file/d/1KSP9_u04a3bioeMBwA8FXrI8jNV0f_PH/view?usp=drivesdk) |

Checkpoints, mammograms, variant records and large exports remain in Drive; no medical data or weights are committed here. A verified link means the target was found through the connected account, not that it is publicly shared or that the supervisor has access.

## Submission files and future work

The original Sprint 1 DOCX/PDF, comparative technical Markdown report and final technical-results Markdown record exist. The consolidated final M3 academic report, presentation and speaker notes **remain pending**; no placeholder download links are provided. Add them to [DELIVERABLES.md](DELIVERABLES.md) only after the files exist and are checked.

Genomic interpretation, paired-data feasibility, evidence integration and dashboard implementation are future work in [ROADMAP.md](ROADMAP.md). Genetic susceptibility does not establish current cancer. The imaging baseline has not undergone clinical validation.
