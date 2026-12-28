# ANKH — progress for Dr. Hisham Hussein

**Meeting:** 29 November 2026  
**Team:** Omar Elhamy and Mohamed Rabie · **Client:** Eng. Paula Kamel

We consolidated the existing imaging, genomic and application work into a
reviewable integration branch without merging main or modifying the imaging branch's active
training files. Repository navigation now separates research, methodology,
results, academic deliverables, source code, experiments, tests and configuration.
We recovered the already prepared foundations paper, experiments paper,
presentation and defense notes from the authorized submission folder; original
reports and experiment history remain unchanged.

The imaging release retains the original YOLOv8s and EfficientNet-B4. Both
checkpoint files were downloaded and their hashes matched the frozen record.
The selected full-pipeline development F1 remains **0.645933** on 348 unique
mammograms; B4 annotated-crop F1 is **0.726790** on 405 crops. ResNet's **0.754717**
is a separate crop reference. The latest KNN/postprocessing work did not justify
promotion. Performance aspirations remain unmet; the closed holdout was not rerun.

The genomic engine processes VCF/MAF, including bounded compressed/multiallelic
inputs and supported unresolved structural calls. Authentic ClinVar GRCh38
examples contain five benign, three likely pathogenic and two pathogenic variants,
with separate uncertain/conflicting examples. Existing GIAB checks show 958/958
comparable genotype agreement using shared HTSlib; authentic-reference checks show
20/20 REF, sequence-equivalence and genotype agreement. These are technical
validation outcomes, not clinical sensitivity or cancer-detection accuracy.

All original submission-manifest files are now cataloged by topic (18/18), with
original sprint reports and genomic documentation separately indexed.

The preserved dashboard now runs the selected checkpoints and genomic engine in
one simultaneous-upload flow. A live check using the real weights, an unannotated real development mammogram
and authentic ClinVar evidence passed, with HTML/JSON exports and explicit
independent pairing. The previous labelled synthetic test remains preserved. A separate real development-mammogram preview and saved-prediction presentation
also passed integration/export checks, without new image inference. The shared
interface preserves probabilities, boxes, optional
segmentation, genomic evidence, sources and limitations. Reports keep inherited
susceptibility separate from current malignancy and do not confirm subtype or
invent combined probabilities. Current exact test/CI outcomes are in the
[verification receipt](../evidence/consolidation_verification_2026-11-28.json).

Remaining requirements are a clinically characterized patient VCF cohort,
verified patient/tumor linkage, trained segmentation and independent clinical
validation. LLM-provider credentials and a hosting target are deployment inputs,
not evidence already obtained. We request clarification of the classification
emphasis in the minutes versus segmentation/subtype requirements in the broader
brief. Independent-modality demonstrations remain our technical validation method.
