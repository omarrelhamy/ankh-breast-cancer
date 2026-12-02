# ANKH

**Breast cancer imaging and genomic evidence research**
UPEI Cairo graduation project · Omar Elhamy and Mohamed Rabie
Supervisor: Dr. Hisham Hussein · Client: Eng. Paula Kamel, Ankh Bio

ANKH combines a two-stage mammography model with an independently sourced genomic
variant evidence engine in one research dashboard. The system accepts images and
VCF/MAF files, displays lesion proposals and variant annotations, and exports a
report with provenance and limitations. **It is a research prototype, not a
clinically validated diagnostic or screening device.**

This integration branch consolidates PR #22 (application), PR #16 (genomics) and
PR #21 (imaging) at documented, verified revisions. Main and active training
branches are unchanged. Start with the [meeting demonstration](docs/DEMO_2026-11-29.md)
and the [requirements checklist](academic/REQUIREMENTS_TRACEABILITY.md).

## Rabie: start here

**This README on `integration/supervisor-demo-2026-11-29` is the canonical entry point.**

1. Follow the [exact setup and demonstration](docs/DEMO_2026-11-29.md).
2. Use the [academic catalog by topic](academic/DELIVERABLES_BY_TOPIC.md) for research,
   methodology, results, genomics, original sprint reports and supporting deliverables.
3. Present the [concise supervisor summary](academic/SUPERVISOR_PROGRESS_2026-11-29.md)
   and [outstanding requirements](academic/REQUIREMENTS_TRACEABILITY.md).

The real development mammogram and authentic genomic records are independently sourced;
all demonstrations retain `unpaired_demo` and do not establish clinical confirmation.

## Repository navigation

| Area | Contents |
| --- | --- |
| [research/](research/README.md) | Computer vision, breast imaging, architecture comparison and bioinformatics research |
| [methodology/](methodology/README.md) | Dataset selection, patient splits, image processing, VCF interpretation and integration methods |
| [results/](results/README.md) | Imaging endpoints, genomic validation, software checks and explicit limitations |
| [academic/](academic/README.md) | Original Sprint 1 reports, recovered papers, presentation, defense notes, milestones and traceability |
| [vision/](vision/README.md) | Existing detector, classifier, inference, segmentation foundation and imaging tests |
| [genomics/](genomics/README.md) | VCF/MAF processing, trusted ClinVar evidence, HTS preprocessing and source manifests |
| [dashboard/](dashboard/README.md) | FastAPI service, preserved dashboard, shared schemas and HTML/JSON reporting |
| [experiments/](experiments/README.md) | Preserved experimental protocols, failed candidates and aggregate results |
| [configs/](configs/README.md) | Selected release configuration and original experiment configurations |
| [tests/](tests/README.md) | Test-suite navigation and reproducible verification commands |
| [docs/](docs/README.md) | Setup, demonstration, repository audit and developer handoff |

## Current evidence

| Endpoint | Cohort / meaning | Result |
| --- | --- | --- |
| Original EfficientNet-B4 crop classifier | 405 annotated development crops | F1 0.726790; AUC 0.835019 |
| ResNet-50 crop reference | Same 405 crops, threshold 0.48 | F1 0.754717; retained as crop reference |
| Selected YOLOv8s + B4 pipeline | 348 corrected unique development mammograms, threshold 0.36 | F1 0.645933 |
| Historical selected-pipeline holdout | One completed evaluation, 709 mammograms | F1 0.628352; AUC 0.696584 |
| ClinVar examples | Authentic variant classifications, not diagnosed patients | 5 benign + 3 likely pathogenic + 2 pathogenic |
| GIAB technical GT comparison | Comparable original biallelic calls; shared HTSlib | 958/958 agreement; not clinical accuracy |
| Reference-aware small-variant checks | Authentic hg38 prefix and 20 variants | 20/20 REF, sequence-equivalence and genotype checks |

The requested F1 aspirations were not reached. KNN and cached-detector candidates
were rejected; the original full pipeline remains selected. Crop F1, detector
mAP, full-image F1 and software test counts measure different things. See the
[results index](results/README.md) for authoritative scopes and source records.
The holdout is closed; the demonstration does not rerun or tune on it. Fresh real-mammogram joint inference is verified in the [demonstration receipt](results/real_mammogram_demonstration_2026-11-28.json). A separate archived presentation uses saved predictions without new inference.

## Architecture

```mermaid
flowchart TD
    I["Mammogram upload"] --> V["YOLOv8s + EfficientNet-B4"]
    G["VCF / MAF upload"] --> B["Parsing, filtering and allele-exact evidence"]
    V --> C["Versioned independent-evidence report"]
    B --> C
    C --> U["Dashboard and HTML / JSON export"]
    C --> L["Optional constrained LLM synthesis"]
    L --> U
```

Imaging retains JSON `1.0`; the shared interface is `ankh.multimodal.v1`, nesting
`ankh.genomics.integration.v1`. Segmentation polygons are optional and explicitly
unavailable when absent. Evidence comparison is deterministic. Inherited genetic
susceptibility is separate from current malignancy; unrelated files do not
establish patient identity or confirm a molecular subtype. No combined malignancy
probability or clinical validation metric is invented.

## Installation and demonstration

For the full imaging demonstration, install Python 3.11 and `uv` 0.13.5 or later
in the 0.13 series on Linux or Windows. From this branch's repository root:

```bash
uv sync --locked
uv pip install --python .venv -r dashboard/requirements-test.txt pysam==0.23.3
```

Use the [exact demonstration instructions](docs/DEMO_2026-11-29.md) to obtain the
already selected checkpoints and verified examples, prepare the local workspace,
start the dashboard and verify exports. A public-data-only demonstration works
without checkpoints. The [genomics handoff](docs/GENOMICS_FINALIZATION_2026-12-02.md)
includes lightweight startup, exact demo inputs and the latest verification.
Medical data and model weights remain outside Git.

The selected deployment configuration is
[configs/imaging-release.example.json](configs/imaging-release.example.json).
It checks both checkpoint hashes and applies the 1024-pixel detector, 0.01
proposal floor, confidence >=0.05, top 10 and 0.36 pipeline threshold. The generic
CLI and standalone 0.44 crop threshold remain distinct. Future model releases are
replaceable through operator configuration without modifying training files.

For a local API-only container: `docker compose up --build`. See
[container and inference setup](dashboard/README.md) for optional vision support,
read-only mounts and access controls.

## Academic deliverables and meeting status

The [recovered submission package](academic/README.md) includes both academic
papers, a 30-slide presentation, defense notes, bibliography and evidence logs.
These are historical review copies dated 14 November, not proof of supervisor
acceptance. The [28 November imaging results](experiments/FINAL_IMAGING_OPTIMIZATION_2026_11_28.md)
and the [current progress report](academic/SUPERVISOR_PROGRESS_2026-11-29.md)
supplement them. Original reports remain unchanged.

Remaining research requirements include a clinically characterized VCF cohort,
verified patient pairing, trained segmentation, subtype validation and independent
clinical evaluation. Live LLM credentials and a production hosting target are
optional deployment inputs. The independent-modality demonstration is useful
technical evidence, not a substitute for those requirements.
