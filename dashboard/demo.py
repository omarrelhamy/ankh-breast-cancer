"""Safe synthetic imaging fixture alongside separately verified public genomic examples."""

import copy

IMAGING = {
    "schema_version": "1.0",
    "image": {"path": "synthetic-imaging-fixture.svg", "width": 800, "height": 1000},
    "lesions": [
        {
            "id": 1,
            "bbox_xyxy": [265.0, 380.0, 425.0, 550.0],
            "detection_confidence": 0.61,
            "malignancy_probability": 0.67,
            "label": "malignant",
        }
    ],
    "summary": {
        "num_lesions": 1,
        "max_malignancy_probability": 0.67,
        "overall_label": "malignant_suspected",
        "classifier_threshold": 0.36,
    },
}
PROVENANCE = {
    "model": "Synthetic imaging fixture — no model inference",
    "model_version": "fixture-v1",
    "source_accession": "synthetic-imaging-only-001",
    "data_kind": "synthetic_fixture",
    "checkpoint_sha256": None,
}
IMAGE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="800" height="1000" viewBox="0 0 800 1000"><rect width="800" height="1000" fill="#13252c"/><g stroke="#31505a" stroke-width="1"><path d="M0 250H800M0 500H800M0 750H800M200 0V1000M400 0V1000M600 0V1000"/></g><ellipse cx="355" cy="495" rx="220" ry="350" fill="#263f48"/><ellipse cx="340" cy="470" rx="110" ry="180" fill="#38545e"/><circle cx="345" cy="465" r="50" fill="#a3b8bd"/><text x="40" y="70" fill="#d8e7e8" font-family="sans-serif" font-size="26">SYNTHETIC IMAGING FIXTURE</text><text x="40" y="925" fill="#9eb8bd" font-family="sans-serif" font-size="21">Not a mammogram · No model inference</text></svg>"""


def imaging_fixture():
    return copy.deepcopy(IMAGING), copy.deepcopy(PROVENANCE)
