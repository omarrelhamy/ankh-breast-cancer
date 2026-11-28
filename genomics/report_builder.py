"""Build a research-only two-stream genomic and imaging report.

Do not infer genetic confirmation or shared-patient identities from two input files.
The clinical significance field must come from externally verified evidence, never
from this report builder. No mutations imply a cancer diagnosis here.
"""
from __future__ import annotations
import json
import copy
import re
from pathlib import Path
from typing import Any

DISCLAIMER = (
    "Research prototype only. Imaging and genomics represent independent, "
    "unpaired evidence streams; neither establishes a clinical diagnosis "
    "or genetic confirmation of the same patient's mammogram."
)
VALID_CLASSES = {
    "benign", "likely_benign", "uncertain_significance", "conflicting",
    "likely_pathogenic", "pathogenic", "unavailable",
}


class ReportError(ValueError):
    """Invalid report input; nothing should be silently inferred."""


def _valid_evidence(entry: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(entry, dict):
        raise ReportError("Each variant evidence entry must be an object")
    required = ("chromosome", "position", "ref", "alt", "reference_build",
                "clinical_significance", "evidence_source")
    if any(key not in entry for key in required):
        raise ReportError("Variant evidence missing required provenance fields")
    if entry["clinical_significance"] not in VALID_CLASSES:
        raise ReportError("Unsupported or ambiguous evidence classification")
    if entry["reference_build"] not in ("GRCh37", "GRCh38"):
        raise ReportError("Unknown reference build; cannot reliably interpret alleles")
    for key in ("chromosome", "ref", "alt"):
        if not isinstance(entry[key], str) or not entry[key].strip():
            raise ReportError(f"Missing or invalid {key}")
    if isinstance(entry["position"], bool) or not isinstance(entry["position"], int) or entry["position"] < 1:
        raise ReportError("Invalid variant position")
    if entry["clinical_significance"] != "unavailable":
        if not isinstance(entry["evidence_source"], str) or not entry["evidence_source"].strip():
            raise ReportError("A clinical classification needs a documented evidence source")
        if not entry.get("condition") or not entry.get("review_status"):
            raise ReportError("Clinical classification needs condition and review status")
    if entry["clinical_significance"] != "unavailable":
        _valid_source(entry.get("evidence_provenance"))
        if entry["evidence_provenance"]["reference_build"] != entry["reference_build"]:
            raise ReportError("Evidence provenance assembly mismatch")
    structural = entry.get('variant_type') == 'structural' and entry['clinical_significance'] == 'unavailable' and entry.get('normalization') == 'structural_coordinates_preserved_not_sequence_normalized'
    if not structural and any(not re.fullmatch(r"[ACGTN]+|-", entry[k]) for k in ("ref", "alt")) or entry["ref"] == entry["alt"]:
        raise ReportError("Unsupported variant alleles")
    return copy.deepcopy(entry)


def _valid_source(source):
    if not isinstance(source, dict):
        raise ReportError("Missing source provenance")
    for key in ("source_accession", "provider", "download_url", "version", "format_version",
                "reference_build", "sha256", "retrieved_at", "access", "file_format", "sample_type"):
        if not isinstance(source.get(key), str) or not source[key].strip():
            raise ReportError("Missing source provenance field: " + key)
    if not re.fullmatch("[0-9a-f]{64}", source["sha256"]):
        raise ReportError("Invalid source hash")
    if source["reference_build"] not in ("GRCh37", "GRCh38") or source["file_format"] not in ("VCF", "MAF"):
        raise ReportError("Unsupported source assembly/format")


def adapt_imaging_v1(original, *, model):
    """Versioned adapter; preserves original frozen imaging JSON without importing models."""
    if not isinstance(original, dict) or original.get("schema_version") != "1.0" or not model:
        raise ReportError("Expected imaging schema 1.0 and explicit model identity")
    lesions, summary = original.get("lesions"), original.get("summary")
    if not isinstance(lesions, list) or not isinstance(summary, dict) or summary.get("num_lesions") != len(lesions):
        raise ReportError("Inconsistent imaging lesion count")
    boxes = []
    scores = []
    for lesion in lesions:
        if not isinstance(lesion, dict):
            raise ReportError("Invalid imaging lesion")
        score, confidence, box = lesion.get("malignancy_probability"), lesion.get("detection_confidence"), lesion.get("bbox_xyxy")
        for value in (score, confidence):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
                raise ReportError("Invalid imaging lesion probability")
        if not isinstance(box, list) or len(box) != 4 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v < 1e9 for v in box):
            raise ReportError("Invalid imaging bounding box")
        if box[2] <= box[0] or box[3] <= box[1]:
            raise ReportError("Invalid imaging bounding box extent")
        boxes.append(dict(zip(("x1", "y1", "x2", "y2"), box), confidence=confidence))
        scores.append(score)
    maximum = max(scores, default=0)
    if summary.get("max_malignancy_probability") != maximum:
        raise ReportError("Inconsistent imaging summary probability")
    result = {"adapter_version": "ankh.imaging.1.0-to-research.v0.1", "source": "frozen_ankh_imaging_prediction",
              "model": model, "evaluation_scope": "research_only", "boxes": boxes,
              "probability_meaning": "mammogram_level_max_detected_lesion_model_output",
              "original_output": copy.deepcopy(original)}
    if scores:
        result["malignancy_probability"] = maximum
    else:
        result["warning"] = "No lesion detected; this does not establish benignity"
    return result


def build_report(
    imaging: dict[str, Any] | None,
    genomic: dict[str, Any] | None,
    *,
    case_id: str = "research-demo",
) -> dict[str, Any]:
    if imaging is None and genomic is None:
        raise ReportError("At least one evidence stream is required")
    if not isinstance(case_id, str) or not case_id or len(case_id) > 128:
        raise ReportError("Invalid research case ID")
    if imaging is not None:
        if not isinstance(imaging, dict) or not imaging.get("model"):
            raise ReportError("Imaging report must identify its model")
        if "malignancy_probability" in imaging:
            value = imaging["malignancy_probability"]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
                raise ReportError("Imaging probability must be between 0 and 1")
    if genomic is not None:
        if not isinstance(genomic, dict):
            raise ReportError("Genomics report must be an object")
        if not genomic.get("source_accession") or not genomic.get("reference_build"):
            raise ReportError("Genomics report needs an explicit source and reference build")
        if genomic["reference_build"] not in ("GRCh37", "GRCh38"):
            raise ReportError("Unknown genomic reference build")
        _valid_source(genomic.get("source"))
        if genomic["source"]["reference_build"] != genomic["reference_build"] or genomic["source"]["source_accession"] != genomic["source_accession"]:
            raise ReportError("Genomics source provenance mismatch")
        variants = genomic.get("variants")
        if not isinstance(variants, list) or len(variants) > 10000:
            raise ReportError("Genomics variants must be a bounded list")
        for entry in variants:
            _valid_evidence(entry)
            if entry["reference_build"] != genomic["reference_build"]:
                raise ReportError("Conflicting reference genome builds")
    return {
        "schema_version": "ankh.research.v0.1",
        "case_id": case_id,
        "linkage_status": "unpaired_demo",
        "imaging": copy.deepcopy(imaging),
        "genomics": copy.deepcopy(genomic),
        "subtype_validation": {
            "status": "not_evaluable",
            "subtype": None,
            "patient_linkage_verified": False,
            "reason_codes": ["no_verified_patient_tumor_linkage",
                             "imaging_model_has_no_subtype_output",
                             "variant_catalog_is_not_a_subtype_assay"],
        },
        "conclusion": {
            "type": "independent_research_evidence_summary",
            "patient_specific_confirmation": False,
            "disclaimer": DISCLAIMER,
        },
    }


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--imaging", type=Path)
    parser.add_argument("--genomics", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case-id", default="research-demo")
    args = parser.parse_args()
    try:
        images = json.loads(args.imaging.read_text(encoding="utf-8")) if args.imaging else None
        variants = json.loads(args.genomics.read_text(encoding="utf-8")) if args.genomics else None
        result = build_report(images, variants, case_id=args.case_id)
        if args.out.exists():
            parser.error("Output exists; refusing to overwrite evidence")
        args.out.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


