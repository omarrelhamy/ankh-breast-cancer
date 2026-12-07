# ANKH — Integration contract v0.1 (22 November 2026)

**Status:** design contract for the 6–10 Dec dashboard sprint. Not an implemented REST server. All data below is *synthetic*, not clinical or patient-associated.

## Design principle

Keep imaging and genetics independently verifiable. Input pairing in a demo does not prove that the data represent the same person. Never output `validated_malignant` or `cancer_confirmed_by_genomics` for an unpaired example.

## Minimal dashboard payload

```json
{
  "schema_version": "ankh.research.v0.1",
  "case_id": "demo-synthetic-001",
  "linkage_status": "unpaired_demo",
  "imaging": {
    "source": "frozen_ankh_imaging_prediction",
    "model": "YOLOv8s + EfficientNet-B4",
    "evaluation_scope": "research_only",
    "malignancy_probability": 0.67,
    "probability_meaning": "mammogram_level_model_output",
    "boxes": [{"x1": 10, "y1": 20, "x2": 100, "y2": 120, "confidence": 0.61}],
    "image_uri": null
  },
  "genomics": {
    "file_format": "VCF",
    "reference_build": "GRCh38",
    "source_accession": "synthetic_demo_only",
    "sample_type": "unknown",
    "variants": [{
      "chromosome": "17",
      "position": 10000,
      "ref": "A",
      "alt": "G",
      "gene": null,
      "clinical_significance": "unavailable",
      "condition": null,
      "review_status": null,
      "evidence_source": null,
      "warning": "Illustrative variant: not a clinically interpreted record"
    }]
  },
  "conclusion": {
    "type": "independent_research_evidence_summary",
    "patient_specific_confirmation": false,
    "disclaimer": "Unpaired research examples; not a clinical diagnosis or genetic confirmation of a mammogram."
  }
}
```

**Do not use these values as model results or as real ClinVar identifiers.** Preserve existing imaging JSON 1.0; transform it via a versioned adapter rather than changing the original inference output.

## API endpoints (planned)

- `POST /api/parse-variants`: receive a local research VCF and return parsed variant records plus explicit warnings. Size/count limits; no assumption of clinical significance.
- `POST /api/report`: accept previously verified imaging JSON and independently sourced variant report, validate each, and generate a combined **independent evidence** report.
- `GET /health`: report service readiness, no patient data.

For MVP avoid open internet mutation-annotation calls at inference time; curate source-verified public variants with versioned local evidence where possible, and state which records cannot be interpreted. Set strict file-size, parsing, content-type and error handling limits; don't log raw genomic sequences or uploaded mammograms.

## Required acceptance tests

1. Valid imaging JSON + valid genomic JSON -> two evidence panels, no false claim of linkage.
2. Missing imaging input -> explicit one-stream report or clear error; never invent malignancy score.
3. Unknown/VUS/conflicting ClinVar finding -> unresolved, never reclassified benign/malignant.
4. Unsupported symbolic/multiallelic VCF -> explicit safe rejection until implemented.
5. Wrong genome assembly / missing source provenance -> explicit warning; no allele annotation.
6. Simulated combined demo -> `linkage_status=unpaired_demo`, `patient_specific_confirmation=false` in JSON, display and export.
7. No source datasets, identifying VCF records or checkpoints embedded in source control.

## Workstream issues

- [Data acquisition #17](https://github.com/omarrelhamy/ankh-breast-cancer/issues/17)
- [Parsing and evidence #18](https://github.com/omarrelhamy/ankh-breast-cancer/issues/18)
- [Dashboard/API #19](https://github.com/omarrelhamy/ankh-breast-cancer/issues/19)
- [QA and handoff #20](https://github.com/omarrelhamy/ankh-breast-cancer/issues/20)

The source-specific `patient_linkage` field may only change from `unpaired_demo` to a verified paired state if an independently verified, permitted patient/sample identifier linkage actually exists.


## Additive genomic contract update — 23 November 2026

VCF processing supports one sample, biallelic haploid/diploid calls and validated GT/DP/GQ/AD/PL/PS/FT fields; optional `quality` and `sample_call` fields are typed in the existing genomic JSON schema. Calls establish neither origin nor patient identity. `build_report` now adds `subtype_validation: {status: "not_evaluable", subtype: null, patient_linkage_verified: false, reason_codes: [...]}`. Existing unpaired status/false confirmation and imaging 1.0 remain unchanged. No request flag can enable subtype confirmation. [Exact API, later paired-engine gates and unresolved requirements](https://github.com/omarrelhamy/ankh-breast-cancer/blob/5ef832b35601f35f2080772db24fb1e65c2d45e3/docs/GENOMICS_VALIDATION_2026-11-23.md).
