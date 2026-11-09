# Ankh Bio roadmap — academic milestones vs engineering sprints

The client meeting brief describes the **academic milestone sequence** below. Our engineering sprints can overlap milestones, but should not rename them or imply that partially implemented later stages count as finished earlier milestones.

| Client milestone | Scope | State (9 Nov 2026) |
| --- | --- | --- |
| **Milestone 1 — Literature review and learning** | Learn CNNs, architectures, prior breast cancer AI techniques, and limitations | Consolidated research report prepared; review pending |
| **Milestone 2 — Data collection and preparation** | Gather mammograms, genetic data, labels, quality and compatibility | CBIS-DDSM processed historically; split quality unverified; genomic access pending |
| **Milestone 3 — Model development and evaluation** | Train baseline and compare settings | Preliminary YOLOv8s/EfficientNet-B4 runs reported; logs and final methodology need audit |
| **Milestone 4 — Genetic verification and implementation** | Variant interpretation, validation design, integration, findings | Unimplemented; design and access decisions pending |

## Sprint 1 academic deliverables
1. Research and computer vision fundamentals (combined submission with task 2).
2. Dataset selection and **dual-dataset gap** (chapter in the same research report).
3. Sample mammogram outputs demonstrating detector and classifier (evidence still needed).

## Next Sprint — as stated in original Sprint 1 report
1. Package lesion location and malignancy score as a standard JSON message (source code exists; demonstrate with genuine model weights).
2. Build a genetic reader after auditing accessible VCF vs MAF sources (not implemented).
3. Combine imaging and genomic findings into a traceable **research-only** report (not implemented).

## Engineering gates before next validation
- Patient-identity overlap and image/mask alignment audit, plus fixed manifest hash.
- Preserve model weights, full training history, model-selection thresholds and package versions in approved external storage.
- Review and test [draft evaluation fix PR #8](https://github.com/omarrelhamy/ankh-breast-cancer/pull/8) before merge; protect the final test set.
- Produce a reproducible sample mammogram → JSON + annotated result.
- Ask the client whether true pixelwise segmentation is essential and how simulated genetic profiles may be shown.

## Product direction
A research decision-support dashboard for two streams; no clinical validation or same-person image/VCF pairing has been established. Do not claim genetic confirmation of subtype from a synthetic fusion example.