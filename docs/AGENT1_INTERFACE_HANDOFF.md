# Agent 1 interface and checkpoint handoff

This integration pins PR #21 at `076f84abae8581687f0e6096b753ac7477e13b91`.
Its source files, trainers, experiment scripts, configurations and lockfile are
copied unchanged. No active branch was edited, deleted or force-pushed. At the
start of consolidation no separate Agent 1 execution agent was attached to this
session; this document is the reviewable handoff rather than a claim of a message
or approval from that agent.

- Selected release: original YOLOv8s 1024 + original EfficientNet-B4. Hashes and
  settings are in [configs/imaging-release.example.json](../configs/imaging-release.example.json).
- Imaging JSON remains `1.0`. [ankh.multimodal.v1](../dashboard/schemas/multimodal.v1.schema.json)
  wraps it with independent genomic evidence and an optional polygon segmentation
  result. Missing segmentation is explicit; boxes are not converted into masks.
- The application adapter lives in `dashboard/inference.py`. It applies the
  selected proposal/retention/threshold policy to an inference instance; it does
  not change training source, checkpoint contents or holdout configuration.
- An improved verified release can change mounted paths, hashes and model_version
  through operator JSON. Preserve the output schema, selected threshold meaning,
  preprocessing and class order. A schema-changing architecture needs an explicit
  adapter, not silent reinterpretation as B4.
- Whole-pipeline threshold 0.36 is distinct from B4 crop threshold 0.44. Detector
  proposal floor 0.01 is distinct from retained confidence 0.05. The source pipeline
  retains original generic CLI defaults; the application release is explicit.
- Runtime smoke testing here uses real weights on a synthetic image. It is not a
  new accuracy result, raw-development replay, holdout execution or clinical validation.
