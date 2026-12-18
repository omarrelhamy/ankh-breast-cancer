"""Validation at the HTTP boundary; the completed genomic engine stays unchanged."""

from __future__ import annotations

import copy
import json
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from jsonschema import Draft202012Validator, ValidationError
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

from genomics.integration import freeze
from .reporting import compare, narrative
from genomics.pipeline import chromosome
from genomics.report_builder import DISCLAIMER, adapt_imaging_v1, build_report

ROOT = Path(__file__).resolve().parents[1]
GENOMIC_SCHEMA = json.loads(
    (ROOT / "genomics/schemas/genomics.v1.schema.json").read_text(encoding="utf-8")
)
VALIDATOR = Draft202012Validator(GENOMIC_SCHEMA)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class ImageInfo(StrictModel):
    path: str = Field(max_length=1024)
    width: StrictInt = Field(gt=0, le=20000)
    height: StrictInt = Field(gt=0, le=20000)


class Lesion(StrictModel):
    id: StrictInt = Field(gt=0)
    bbox_xyxy: list[StrictInt | StrictFloat] = Field(min_length=4, max_length=4)
    detection_confidence: StrictInt | StrictFloat = Field(ge=0, le=1)
    malignancy_probability: StrictInt | StrictFloat = Field(ge=0, le=1)
    label: Literal["benign", "malignant"]


class ImagingSummary(StrictModel):
    num_lesions: StrictInt = Field(ge=0, le=100)
    max_malignancy_probability: StrictInt | StrictFloat = Field(ge=0, le=1)
    overall_label: Literal["benign", "malignant_suspected", "no_lesion_detected"]
    classifier_threshold: StrictInt | StrictFloat = Field(ge=0, le=1)


class ImagingInput(StrictModel):
    schema_version: Literal["1.0"]
    image: ImageInfo
    lesions: list[Lesion] = Field(max_length=100)
    summary: ImagingSummary


class ImagingProvenance(StrictModel):
    model: str = Field(min_length=1, max_length=200)
    model_version: str = Field(min_length=1, max_length=200)
    source_accession: str = Field(min_length=1, max_length=200)
    data_kind: Literal["research_output", "synthetic_fixture"]
    input_kind: Literal["research_image", "synthetic_fixture"] | None = None
    pipeline_config_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    detector_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    checkpoint_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


def adapt_imaging(value, provenance):
    parsed = ImagingInput.model_validate(value)
    source = ImagingProvenance.model_validate(provenance)
    if source.input_kind is None:
        source.input_kind = "synthetic_fixture" if source.data_kind == "synthetic_fixture" else "research_image"
    if parsed.image.width * parsed.image.height > 50_000_000:
        raise ValueError("Imaging dimensions exceed 50 megapixels")
    ids = [v.id for v in parsed.lesions]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate lesion IDs")
    for lesion in parsed.lesions:
        x1, y1, x2, y2 = lesion.bbox_xyxy
        if (
            not 0 <= x1 < x2 <= parsed.image.width
            or not 0 <= y1 < y2 <= parsed.image.height
        ):
            raise ValueError("Lesion box lies outside image dimensions")
    expected = (
        "no_lesion_detected"
        if not parsed.lesions
        else (
            "malignant_suspected"
            if any(v.label == "malignant" for v in parsed.lesions)
            else "benign"
        )
    )
    if parsed.summary.overall_label != expected:
        raise ValueError("Inconsistent imaging summary label")
    # Do not recompute threshold labels from rounded probabilities in schema 1.0.
    result = adapt_imaging_v1(value, model=source.model)
    result["provenance"] = source.model_dump()
    result["data_kind"] = source.data_kind
    result["provenance_status"] = (
        "caller_attributed_model_identity_not_checkpoint_reverified"
    )
    return result


def validate_genomic(value, catalog):
    """Recheck reference assertions. JSON alone cannot reverify the original input hash."""
    original_input_source = None
    if isinstance(value, dict) and value.get('schema_version') == 'ankh.genomics.integration.v1':
        schema = json.loads((ROOT / 'genomics/schemas/integration.v1.schema.json').read_text())
        try:
            Draft202012Validator(schema).validate(value)
        except ValidationError as exc:
            raise ValueError('Invalid genomic integration envelope') from exc
        original_input_source = value['input_source']
        value = value['genomics']
    try:
        VALIDATOR.validate(value)
    except ValidationError as exc:
        raise ValueError("Genomic JSON does not conform to ankh.genomics.v1") from exc
    if len(value["variants"]) > 2000:
        raise ValueError("Dashboard limit is 2000 retained variants")
    src = value["source"]
    for key in ("reference_build", "source_accession", "file_format", "sample_type"):
        if value[key] != src[key]:
            raise ValueError("Genomic/source metadata mismatch")
    if src["sample_type"] not in (
        "unknown",
        "germline",
        "somatic",
        "reference_catalog",
        "synthetic",
    ):
        raise ValueError("Unknown genomic sample type")
    if src["access"] != "synthetic" and not safe_url(src["download_url"]):
        raise ValueError("Genomic provenance requires an HTTPS source URL")
    datetime.fromisoformat(src["retrieved_at"])
    counts = value["counts"]
    if counts["retained"] != len(value["variants"]) or counts["input"] != counts[
        "retained"
    ] + sum(counts["excluded"].values()):
        raise ValueError("Inconsistent genomic counts")
    source_fields = {
        "source_accession",
        "provider",
        "download_url",
        "version",
        "format_version",
        "reference_build",
        "sha256",
        "retrieved_at",
        "access",
        "file_format",
        "sample_type",
        "file_name",
        "original_sha256",
        "derivation",
        "size_bytes",
        "md5",
        "project",
        "data_type",
        "workflow",
        "updated_datetime",
    }
    result = {
        k: copy.deepcopy(value[k])
        for k in (
            "schema_version",
            "file_format",
            "reference_build",
            "source_accession",
            "sample_type",
            "source",
            "variants",
            "counts",
            "warnings",
        )
    }
    result["source"] = {k: v for k, v in result["source"].items() if k in source_fields}
    if original_input_source is not None:
        if original_input_source['reference_build'] != value['reference_build'] or (original_input_source['access'] != 'synthetic' and not safe_url(original_input_source['download_url'])):
            raise ValueError('Original genomic provenance assembly/source mismatch')
        result['original_input_source'] = {k: copy.deepcopy(v) for k, v in original_input_source.items() if k in source_fields}
    if "filter_policy" in value:
        result["filter_policy"] = copy.deepcopy(value["filter_policy"])
    for entry in result["variants"]:
        chromosome(entry["chromosome"])
        call = entry.get('sample_call')
        if call:
            from genomics.vcf_reader import sample_call
            fields = ['GT'] + [k for k in ('DP', 'GQ', 'AD', 'PL', 'PS', 'FT') if k in call]
            def encoded(v):
                if isinstance(v, list):
                    return ','.join(encoded(n) for n in v)
                return '.' if v is None else str(v)
            canonical = sample_call(':'.join(fields), ':'.join([call['genotype']] + [encoded(call[k]) for k in fields[1:]]),
                                    allele_count=call.get('original_allele_count', 2), selected_alt=call.get('selected_alt_index', 1))
            if canonical != call or call['state'] != 'alternate_present':
                raise ValueError('Inconsistent retained genotype semantics')
        if entry["reference_build"] != value["reference_build"]:
            raise ValueError("Variant/reference assembly mismatch")
        if entry["clinical_significance"] != "unavailable":
            if not catalog:
                raise ValueError(
                    "Clinical evidence cannot be verified: local catalog unavailable"
                )
            if "-" in (entry["ref"], entry["alt"]):
                raise ValueError("MAF indel clinical assertions are unsupported")
            evidence = catalog.lookup(
                entry["reference_build"],
                entry["chromosome"],
                entry["position"],
                entry["ref"],
                entry["alt"],
            )
            if not evidence or any(
                entry.get(k) != v
                for k, v in evidence.items()
                if k != "evidence_provenance"
            ):
                raise ValueError(
                    "Clinical assertion differs from verified allele-exact local evidence"
                )
            declared = entry.get("evidence_provenance", {})
            if any(
                declared.get(k) != evidence["evidence_provenance"].get(k)
                for k in (
                    "sha256",
                    "download_url",
                    "reference_build",
                    "version",
                    "source_accession",
                )
            ):
                raise ValueError(
                    "Clinical evidence provenance differs from trusted catalog"
                )
            entry["evidence_provenance"] = copy.deepcopy(evidence["evidence_provenance"])
        elif entry["interpretation_status"] != "unresolved":
            raise ValueError("Unavailable evidence must remain unresolved")
        entry['normalized_variant_id'] = '{reference_build}:{chromosome}:{position}:{ref}:{alt}'.format(**entry)
        # Only known engine fields leave the HTTP boundary; no arbitrary diagnostic extensions.
        allowed = {
            "chromosome",
            "position",
            "ref",
            "alt",
            "reference_build",
            "gene",
            "clinical_significance",
            "condition",
            "review_status",
            "evidence_source",
            "original_variant",
            "normalization",
            "filter",
            "warnings",
            "clinical_significance_raw",
            "condition_ids",
            "evidence_accession",
            "allele_id",
            "reported_origins",
            "germline_submission_accessions",
            "conflicting_assertions_raw",
            "somatic_oncogenicity",
            "somatic_clinical_impact",
            "evidence_context",
            "evidence_provenance",
            "somatic_consequence",
            "variant_type",
            "end_position",
            "interpretation_status", "sample_call", "quality", "normalized_variant_id",
        }
        for key in list(entry):
            if key not in allowed:
                del entry[key]
    build_report(None, result)
    result["verification"] = {
        "reference_assertions": "checked_against_local_catalog"
        if catalog
        else "catalog_unavailable",
        "original_input_bytes": "not_reverified_from_json_alone",
    }
    return result


def combined_report(payload, catalog):
    if not isinstance(payload, dict) or set(payload) - {
        "case_id",
        "segmentation",
        "imaging",
        "imaging_provenance",
        "genomics",
    }:
        raise ValueError("Unsupported combined-report fields")
    imaging = (
        adapt_imaging(payload["imaging"], payload.get("imaging_provenance"))
        if payload.get("imaging") is not None
        else None
    )
    genomic = (
        validate_genomic(payload["genomics"], catalog)
        if payload.get("genomics") is not None
        else None
    )
    result = build_report(imaging, genomic, case_id=payload.get("case_id", "unpaired-research-demo"))
    comparison = compare(imaging, genomic)
    result['integration'] = {
        'schema_version': 'ankh.multimodal.v1',
        'imaging': imaging,
        'genomics': freeze(genomic) if genomic else None,
        'segmentation': validate_segmentation(payload.get('segmentation'), payload.get('imaging')),
        'evidence_comparison': comparison,
        'limitations': ['Unverified patient pairing', 'No clinical validation', 'No combined malignancy probability'],
    }
    if genomic and genomic.get('original_input_source'):
        result['integration']['genomics']['input_source'] = copy.deepcopy(genomic['original_input_source'])
        result['integration']['genomics']['processing'] = {'status': 'attributed_import_not_reexecuted', 'original_bytes': 'not_reverified_from_json_alone'}
    result['narrative'] = narrative(comparison)
    Draft202012Validator(json.loads((ROOT / 'dashboard/schemas/multimodal.v1.schema.json').read_text())).validate(result['integration'])
    return result


def safe_url(value):
    try:
        url = urlparse(value or "")
        return (
            url.scheme == "https"
            and bool(url.hostname)
            and not url.username
            and not url.password
        )
    except ValueError:
        return False


def html_report(report, view=None):
    """Self-contained, script-free HTML; all user/source text escaped.

    With ``view`` (checked by branded.clean_view) the file opens with the dashboard's
    plain-language page in the visitor's language; the technical evidence follows.
    """
    from .branded import ANKH, CSS, fonts, front

    e = lambda x: escape(str(x), quote=True)
    image, genome = report["imaging"], report["genomics"]
    lang = view["lang"] if view else "en"
    parts = [
        '<!doctype html><html lang="' + lang + '" dir="' + ("rtl" if lang == "ar" else "ltr") + '"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>ANKH research report</title>',
        "<style>" + fonts(lang) + CSS + "</style><body>",
        front(view) if view else '<header class="hd">' + ANKH + '<span class="word">ANKH</span><span class="chip">Not a diagnosis</span></header>',
        '<section class="tech" lang="en" dir="ltr"><h2>' + e(view["labels"]["tech"] if view else "Technical details") + "</h2>"
        + ('<p class="note">' + e(view["labels"]["tech_note"]) + "</p>" if view and view["labels"]["tech_note"] else "")
        + "<h3 class=\"tech-title\">Independent research evidence</h3><aside><strong>Unpaired demonstration · Not a clinical diagnosis</strong><br>"
        + e(DISCLAIMER)
        + "<br>patient_specific_confirmation: false</aside>",
        "<p>Research reference: "
        + e(report["case_id"])
        + "</p><h2>Imaging evidence</h2>",
    ]
    if image:
        p = image.get("malignancy_probability")
        parts += [
            "<p>Data kind: "
            + e(image["data_kind"])
            + " · Input kind: " + e(image["provenance"].get("input_kind", "research_image"))
            + " · Model output: "
            + (
                e(f"{p:.1%}")
                if p is not None
                else "No lesion detected; no benign probability inferred"
            )
            + "</p>",
            "<p>Model: "
            + e(image["model"])
            + " · Version: "
            + e(image["provenance"]["model_version"])
            + "</p>",
            "<p>Source: "
            + e(image["provenance"]["source_accession"])
            + " · Checkpoint SHA256: "
            + e(
                image["provenance"]["checkpoint_sha256"]
                or "not provided / not reverified"
            )
            + "</p>",
            "<pre>" + e(json.dumps(image["boxes"], indent=2)) + "</pre>",
        ]
    else:
        parts.append("<p>No imaging evidence supplied.</p>")
    parts.append("<h2>Genomic evidence</h2>")
    if genome:
        src = genome["source"]
        parts += [
            "<p>Variant classifications describe variants, not benign/malignant patients. Pathogenicity does not establish current cancer. Germline and somatic interpretations differ.</p>",
            "<p>Assembly: "
            + e(genome["reference_build"])
            + " · Sample context: "
            + e(genome["sample_type"])
            + "</p>",
            "<p>Source: "
            + e(src["provider"])
            + " / "
            + e(src["source_accession"])
            + " · Version: "
            + e(src["version"])
            + "</p>",
            "<p>Input SHA256 (attributed): " + e(src["sha256"]) + "</p>",
        ]
        if safe_url(src["download_url"]):
            parts.append(
                '<p>Source download: <a href="'
                + e(src["download_url"])
                + '">'
                + e(src["download_url"])
                + "</a></p>"
            )
        parts.append(
            "<table><thead><tr><th>Allele / gene</th><th>Variant classification</th><th>Condition / review</th><th>Evidence / uncertainty</th></tr></thead><tbody>"
        )
        for v in genome["variants"]:
            citation = (
                '<a href="' + e(v["evidence_source"]) + '">ClinVar record</a>'
                if safe_url(v["evidence_source"])
                else "No verified local reference evidence"
            )
            onc = v.get("somatic_oncogenicity", {}).get("classification_raw")
            parts.append(
                "<tr><td>"
                + e(f"{v['chromosome']}:{v['position']} {v['ref']}>{v['alt']}")
                + "<br>"
                + e(v["gene"] or "Unknown gene")
                + "</td><td>"
                + e(v["clinical_significance"])
                + "<br>"
                + e(v["interpretation_status"])
                + "</td><td>"
                + e(v["condition"] or "Unavailable")
                + "<br>"
                + e(v["review_status"] or "Unavailable")
                + "</td><td>"
                + citation
                + "<br>"
                + e("; ".join(v["warnings"]))
                + ("<br>Separate somatic oncogenicity: " + e(onc) if onc else "")
                + "</td></tr>"
            )
        parts += [
            "</tbody></table><h3>Warnings</h3><p>"
            + "<br>".join(e(w) for w in genome["warnings"])
            + "</p>",
            "<p>Verification: " + e(json.dumps(genome.get("verification"))) + "</p>",
        ]
    else:
        parts.append("<p>No genomic evidence supplied.</p>")
    parts += [
        "<h2>Research synthesis</h2><p>" + e(report.get("narrative", {}).get("text", "")) + "</p><h2>Segmentation</h2><p>" + e(segmentation_text(report.get("integration", {}).get("segmentation"))) + "</p><h2>Conclusion</h2><p>"
        + e(report["conclusion"]["disclaimer"])
        + '</p><small class="schema">Schema: ankh.research.v0.1 · linkage_status: unpaired_demo</small></section></body></html>'
    ]
    return "".join(parts)



def segmentation_text(value):
    """One line for the HTML report instead of the raw polygon list."""
    if not value or value.get('status') != 'available':
        return 'No lesion outlines (outlines are drawn for masses only, when the outline model is loaded).'
    n = len(value['polygons'])
    return f"{n} lesion outline{'s' if n != 1 else ''} drawn inside the detector boxes by {value['model_version']} (research output, not a measurement)."


def validate_segmentation(value, imaging):
    if value is None:
        return {'status': 'unavailable', 'polygons': [], 'model_version': None}
    if not imaging or not isinstance(value, dict) or set(value) != {'status', 'polygons', 'model_version'}:
        raise ValueError('Segmentation requires imaging and the versioned polygon contract')
    if value['status'] not in ('available', 'unavailable') or not isinstance(value['polygons'], list) or len(value['polygons']) > 100:
        raise ValueError('Invalid segmentation status/polygon budget')
    if value['status'] == 'unavailable':
        if value['polygons'] or value['model_version'] is not None:
            raise ValueError('Unavailable segmentation cannot contain outputs')
        return copy.deepcopy(value)
    if not isinstance(value['model_version'], str) or not 1 <= len(value['model_version']) <= 200 or not value['polygons']:
        raise ValueError('Available segmentation requires model provenance and polygons')
    width, height = imaging['image']['width'], imaging['image']['height']
    for polygon in value['polygons']:
        if not isinstance(polygon, list) or not 3 <= len(polygon) <= 1000:
            raise ValueError('Invalid segmentation polygon')
        for point in polygon:
            if not isinstance(point, list) or len(point) != 2 or any(type(n) not in (int, float) for n in point) or not (0 <= point[0] <= width and 0 <= point[1] <= height):
                raise ValueError('Segmentation point outside imaging dimensions')
    return copy.deepcopy(value)
