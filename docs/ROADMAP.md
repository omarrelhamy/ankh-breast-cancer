# Milestones and next steps

These are the four milestones from our initial client meeting notes. Work on later milestones has started early, but each milestone still has unfinished items.

| Milestone | Requirements | Where we are |
| --- | --- | --- |
| **1 — Literature review and learning** | Learn computer vision/CNNs, compare breast cancer detection methods, understand limitations | Research report drafted; needs review |
| **2 — Data collection and preparation** | Gather imaging and genetic data, prepare it, check labels and compatibility | CBIS-DDSM prepared in earlier work; split audit pending; genetic file access pending |
| **3 — Model development and evaluation** | Train a baseline CNN, measure results, try and compare improvements | Initial YOLOv8s and EfficientNet-B4 runs reported; logs, final evaluation and comparisons pending |
| **4 — Genetic verification and implementation** | Define genetic verification, develop the method and evaluate the combined approach | Not built yet |

## Next steps, in order

### 1. Finish the Sprint 1 submission
Review the combined research/dataset document and add real sample model outputs. Update the sprint task table with the team's actual hours.

### 2. Check what we've trained
Retrieve model weights, logs and settings from Colab/Drive. Audit patient overlap, mask alignment and the train/validation/test split. Fix any data issues before interpreting final scores.

### 3. Demonstrate the imaging pipeline
Run a few mammograms through YOLOv8s and EfficientNet-B4. Save the annotated images and JSON predictions and record which checkpoints produced them.

### 4. Improve the baseline
Review the evaluation changes in [PR #8](https://github.com/omarrelhamy/ankh-breast-cancer/pull/8), run tests and compare model settings using validation data. Document detection performance separately from classification.

### 5. Start the genetics work
Check accessible TCGA-BRCA mutation files and their formats. Build a tested variant reader using appropriately annotated real records or clearly labeled test fixtures.

### 6. Connect the two parts
Combine results into a traceable research report, then develop the dashboard and container setup. Until we have properly paired data and an appropriate validation method, combined examples are demonstrations, not clinical genetic confirmation.

## Questions for the next supervisor/client review

- Is detecting lesion boxes enough, or do we also need pixel-level segmentation?
- Is a simulated image/genetic integration acceptable for the prototype?
- Which genomic data format and variant annotation method should we use?
- What results and evidence will count as completing Milestones 2 and 3?
