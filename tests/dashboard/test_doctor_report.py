"""The doctor report: plain words, marked areas, model facts that match the README."""
import os
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.app import create_app
from dashboard.demo import imaging_fixture
from dashboard.doctor_report import MODEL_FACTS, doctor_report
from dashboard.integration import adapt_imaging, combined_report

ROOT = Path(__file__).resolve().parents[2]


def report_for(lesions):
    original, source = imaging_fixture()
    original["lesions"] = lesions
    original["summary"].update(
        num_lesions=len(lesions),
        max_malignancy_probability=max([v["malignancy_probability"] for v in lesions], default=0),
        overall_label=(
            "no_lesion_detected" if not lesions
            else "malignant_suspected" if any(v["label"] == "malignant" for v in lesions) else "benign"
        ),
    )
    return {
        "case_id": "demo",
        "imaging": adapt_imaging(original, source),
        "genomics": None,
        "conclusion": {"disclaimer": "Research use only."},
    }


LESION = {"id": 1, "bbox_xyxy": [265.0, 380.0, 425.0, 550.0], "detection_confidence": 0.61,
          "malignancy_probability": 0.67, "label": "malignant"}


class DoctorReportTests(unittest.TestCase):
    def test_states_use_the_design_words_and_never_green_or_healthy(self):
        for lesions, words in (
            ([LESION], "Likely cancer"),
            ([dict(LESION, label="benign", malignancy_probability=0.1)], "Unsure: doctor must check"),
            ([], "No suspicious area found"),
        ):
            html = doctor_report(report_for(lesions))
            self.assertIn(words, html)
            self.assertIn("Not a diagnosis", html)
            self.assertIn("ANKH", html)
            self.assertNotIn("healthy", html.lower().replace("healthy scans", ""))
            self.assertNotRegex(html, r"#(0|1)[0-9a-f]{5};?[^}]*green")

    def test_marked_area_and_model_specs_are_shown(self):
        html = doctor_report(report_for([LESION]))
        self.assertIn("Area 1", html)
        self.assertIn("67%", html)
        self.assertIn("center of the image", html)
        self.assertIn("About the model", html)
        self.assertIn("Demonstration data: no real model ran", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("<img", html)

    def test_user_text_is_escaped(self):
        data = report_for([LESION])
        data["case_id"] = "<script>alert(1)</script>"
        html = doctor_report(data)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_model_facts_match_the_readme(self):
        readme = (ROOT / "README.md").read_text()
        row = next(l for l in readme.splitlines() if l.startswith("| **Final system, test**"))
        found = [float(x) for x in re.findall(r"\b\d\.\d{3}\b", row)]
        for key in ("recall", "precision", "specificity", "auc"):
            self.assertIn(MODEL_FACTS[key], found, key)
        self.assertIn(f"{MODEL_FACTS['threshold']}", readme)
        self.assertIn(f"{MODEL_FACTS['test_mammograms']} ({MODEL_FACTS['test_malignant']} malignant)", row)


class DownloadTests(unittest.TestCase):
    def setUp(self):
        with patch.dict(os.environ, {}, clear=True):
            self.client = TestClient(create_app())
        self.addCleanup(self.client.close)

    def test_example_vcf_is_an_attachment_safari_will_not_open_as_a_contact(self):
        r = self.client.get("/api/example-vcf")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.headers["content-disposition"].startswith("attachment;"))
        self.assertIn("example.vcf", r.headers["content-disposition"])
        self.assertEqual(r.headers["content-type"].split(";")[0], "application/octet-stream")
        self.assertEqual(r.headers["x-content-type-options"], "nosniff")


if __name__ == "__main__":
    unittest.main()
