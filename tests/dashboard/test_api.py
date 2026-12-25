"""HTTP integration tests: synthetic imaging/invalid inputs plus genuine public genomics."""

import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from dashboard.app import MANIFEST, create_app
from dashboard.demo import imaging_fixture

VCF = b"##fileformat=VCFv4.2\n##reference=GRCh38\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n17\t100\t.\tA\tG\t.\tPASS\t.\n"


def provenance(raw=VCF):
    import hashlib

    return {
        "source_accession": "synthetic-http-fixture",
        "provider": "synthetic",
        "download_url": "synthetic://fixture",
        "version": "1",
        "format_version": "VCFv4.2",
        "reference_build": "GRCh38",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "retrieved_at": "2026-11-22",
        "access": "synthetic",
        "file_format": "VCF",
        "sample_type": "synthetic",
    }


class ApiTests(unittest.TestCase):
    def setUp(self):
        with patch.dict(os.environ, {}, clear=True):
            self.app = create_app()
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)

    def upload(
        self, raw=VCF, source=None, name="synthetic.vcf", mime="text/plain", **fields
    ):
        return self.client.post(
            "/api/parse-variants",
            files={"file": (name, raw, mime)},
            data={
                "file_format": "VCF",
                "provenance": json.dumps(
                    source if source is not None else provenance(raw)
                ),
                **fields,
            },
        )

    def imaging_payload(self):
        imaging, prov = imaging_fixture()
        return {"imaging": imaging, "imaging_provenance": prov}

    def test_health_and_dashboard(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["catalog_ready"])
        r = self.client.get("/")
        self.assertIn("Not a diagnosis", r.text)
        self.assertEqual(r.headers["cache-control"], "no-store")
        self.assertIn("script-src 'self'", r.headers["content-security-policy"])
        self.assertEqual(self.client.get("/api/demo").status_code, 503)

    def test_example_vcf_downloads_as_attachment(self):
        # Safari shows text files instead of saving them unless the server says attachment.
        r = self.client.get('/api/example-vcf')
        self.assertEqual(r.status_code, 200)
        self.assertIn('attachment', r.headers['content-disposition'])
        self.assertTrue(r.text.startswith('##fileformat=VCF'))

    def test_parse_and_independent_combined_report(self):
        r = self.upload()
        self.assertEqual(r.status_code, 200, r.text)
        g = r.json()
        self.assertEqual(g["variants"][0]["clinical_significance"], "unavailable")
        self.assertEqual(
            g["verification"]["original_input_bytes"],
            "sha256_verified_during_this_request",
        )
        payload = {**self.imaging_payload(), "genomics": g}
        report = self.client.post("/api/report", json=payload)
        self.assertEqual(report.status_code, 200, report.text)
        v = report.json()
        self.assertEqual(v["schema_version"], "ankh.research.v0.1")
        self.assertEqual(v["linkage_status"], "unpaired_demo")
        self.assertFalse(v["conclusion"]["patient_specific_confirmation"])
        self.assertEqual(v["imaging"]["original_output"], payload["imaging"])
        self.assertEqual(
            v["genomics"]["variants"][0]["interpretation_status"], "unresolved"
        )

    def test_missing_provenance_and_hash_mismatch(self):
        self.assertEqual(self.upload(source={}).status_code, 422)
        self.assertEqual(
            self.upload(source=dict(provenance(), sha256="0" * 64)).status_code, 422
        )

    def test_browser_vcf_mime_still_requires_variant_content(self):
        self.assertEqual(self.upload(mime="text/vcard").status_code, 200)
        self.assertEqual(
            self.upload(raw=b"BEGIN:VCARD\nEND:VCARD", mime="text/vcard").status_code,
            422,
        )

    def test_unsafe_names_mime_and_empty(self):
        for kwargs in [
            {"name": "../sample.vcf"},
            {"name": "sample.bcf"},
            {"mime": "text/html"},
            {"raw": b""},
        ]:
            self.assertIn(self.upload(**kwargs).status_code, (415, 422))

    def test_bad_vcf_and_unsupported_calls(self):
        for data in [
            b"invalid",
            VCF.replace(b"\tG\t", b"\tG,C\t"),
            VCF.replace(b"\tG\t", b"\t<DEL>\t"),
        ]:
            self.assertEqual(self.upload(raw=data).status_code, 422)

    def test_limits_check_real_stream_not_only_header(self):
        with patch("dashboard.app.MAX_FILE", 80):
            self.assertEqual(self.upload().status_code, 413)
        self.assertEqual(
            self.client.post(
                "/api/report",
                content=b"{}",
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": "5000000",
                },
            ).status_code,
            413,
        )
        with patch("dashboard.app.MAX_JSON", 32):
            chunks = iter([b"{" + b" " * 20, b" " * 20 + b"}"])
            r = self.client.post(
                "/api/report",
                content=chunks,
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(r.status_code, 413)

    def test_no_uploads_left_after_success_or_failure(self):
        before = set(Path(tempfile.gettempdir()).glob("ankh-upload-*"))
        self.upload()
        self.upload(raw=b"invalid")
        self.assertEqual(before, set(Path(tempfile.gettempdir()).glob("ankh-upload-*")))

    def test_encoded_and_cross_origin_requests(self):
        self.assertEqual(
            self.client.post(
                "/api/report", content=b"{}", headers={"Content-Encoding": "gzip"}
            ).status_code,
            415,
        )
        self.assertEqual(
            self.client.post(
                "/api/report", json={}, headers={"Origin": "https://other.example"}
            ).status_code,
            403,
        )

    def test_invalid_json_and_content_type(self):
        for data in ["{", '{"genomics":null,"genomics":{}}', '{"x":NaN}']:
            self.assertEqual(
                self.client.post(
                    "/api/report",
                    content=data,
                    headers={"Content-Type": "application/json"},
                ).status_code,
                422,
            )
        self.assertEqual(self.client.post("/api/report", content="{}").status_code, 415)
        self.assertEqual(self.client.post("/api/report", json={}).status_code, 422)

    def test_wrong_assembly(self):
        self.assertEqual(
            self.upload(
                source=dict(provenance(), reference_build="GRCh37")
            ).status_code,
            422,
        )

    def test_one_streams_and_no_detection(self):
        g = self.upload().json()
        r = self.client.post("/api/report", json={"genomics": g}).json()
        self.assertIsNone(r["imaging"])
        payload = self.imaging_payload()
        payload["imaging"]["lesions"] = []
        payload["imaging"]["summary"].update(
            num_lesions=0,
            max_malignancy_probability=0,
            overall_label="no_lesion_detected",
        )
        r = self.client.post("/api/report", json=payload)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn("malignancy_probability", r.json()["imaging"])
        self.assertIsNone(r.json()["genomics"])

    def test_inconsistent_boxes_and_boolean_probabilities(self):
        for field, value in [
            ("bbox_xyxy", [0, 1, 900, 100]),
            ("malignancy_probability", True),
        ]:
            p = self.imaging_payload()
            p["imaging"]["lesions"][0][field] = value
            self.assertEqual(self.client.post("/api/report", json=p).status_code, 422)
        p = self.imaging_payload()
        p["imaging"]["summary"]["num_lesions"] = 2
        self.assertEqual(self.client.post("/api/report", json=p).status_code, 422)
        p = self.imaging_payload()
        del p["imaging_provenance"]
        self.assertEqual(self.client.post("/api/report", json=p).status_code, 422)

    def test_counts_and_fabricated_diagnosis_rejected(self):
        g = self.upload().json()
        g["counts"]["retained"] = 20
        self.assertEqual(
            self.client.post("/api/report", json={"genomics": g}).status_code, 422
        )
        p = self.imaging_payload()
        p["patient_specific_confirmation"] = True
        self.assertEqual(self.client.post("/api/report", json=p).status_code, 422)

    def test_forged_clinical_assertion_rejected(self):
        g = self.upload().json()
        v = g["variants"][0]
        v.update(
            clinical_significance="pathogenic",
            condition="fake",
            review_status="fake",
            evidence_source="https://example.org/fake",
            evidence_provenance=provenance(),
        )
        self.assertEqual(
            self.client.post("/api/report", json={"genomics": g}).status_code, 422
        )

    def test_imaging_upload_and_preview(self):
        p = self.imaging_payload()
        out = BytesIO()
        Image.new("L", (800, 1000), 110).save(out, format="PNG")
        r = self.client.post(
            "/api/imaging",
            files={
                "imaging_json": (
                    "synthetic.json",
                    json.dumps(p["imaging"]),
                    "application/json",
                ),
                "image": ("synthetic.png", out.getvalue(), "image/png"),
            },
            data={"provenance": json.dumps(p["imaging_provenance"])},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["preview"].startswith("data:image/png;base64,"))
        self.assertEqual(r.json()["imaging"]["original_output"], p["imaging"])

    def test_bad_preview_and_dimensions(self):
        p = self.imaging_payload()
        out = BytesIO()
        Image.new("L", (80, 100)).save(out, format="PNG")
        for data in [b"bad", out.getvalue()]:
            r = self.client.post(
                "/api/imaging",
                files={
                    "imaging_json": (
                        "synthetic.json",
                        json.dumps(p["imaging"]),
                        "application/json",
                    ),
                    "image": ("synthetic.png", data, "image/png"),
                },
                data={"provenance": json.dumps(p["imaging_provenance"])},
            )
            self.assertEqual(r.status_code, 422)

    def test_unreadable_image_after_ultralytics_patches_pillow(self):
        from unittest.mock import patch
        from dashboard.app import preview_image
        from dashboard.branded import clean_figure

        missing = ModuleNotFoundError("No module named 'pi_heif'")
        with patch("PIL.Image.open", side_effect=missing):
            with self.assertRaisesRegex(ValueError, "Invalid or oversized"):
                preview_image(b"bad", {"width": 1, "height": 1})
            with self.assertRaisesRegex(ValueError, "not a readable image"):
                clean_figure("data:image/png;base64,YmFk")

    def test_download_branded_view_is_escaped_and_checked(self):
        import base64, io
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (40, 50), "black").save(buf, format="PNG")
        view = {
            "lang": "ar",
            "labels": {"notdx": "Not a diagnosis", "findings": "<b>x</b>"},
            "case": "Case <img src=x onerror=alert(1)>",
            "verdict": {"look": "unsure", "word": "Unsure", "text": "A doctor must check."},
            "findings": [{"n": "1", "look": "likely", "label": "Likely cancer", "meta": "", "score": "75", "why": "<script>"}],
            "next": {"head": "Show a doctor soon.", "text": ""},
            "figure": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
        }
        p = dict(self.imaging_payload(), view=view)
        r = self.client.post("/api/report/download?format=html", json=p)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn('lang="ar" dir="rtl"', r.text)
        self.assertIn("data:image/jpeg;base64,", r.text)
        self.assertIn("@font-face", r.text)
        self.assertNotIn("<script>", r.text)
        self.assertNotIn("<img src=x", r.text)
        self.assertIn("patient_specific_confirmation: false", r.text)
        self.assertNotIn("green", r.text.lower())
        for bad in (
            dict(view, look="x"),
            dict(view, verdict={"look": "healthy", "word": "", "text": ""}),
            dict(view, figure="data:text/html;base64,PGI+"),
            dict(view, figure="data:image/png;base64,aGVsbG8="),
            dict(view, case="x" * 5000),
        ):
            r = self.client.post("/api/report/download?format=html", json=dict(self.imaging_payload(), view=bad))
            self.assertEqual(r.status_code, 422, r.text)

    def test_download_pdf_in_both_languages(self):
        import base64, io
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (40, 90), "black").save(buf, format="PNG")
        figure = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        for lang, word in (("en", "Likely cancer"), ("ar", "سرطان مرجّح")):
            view = {
                "lang": lang,
                "labels": {"notdx": "Not a diagnosis", "findings": "Spots", "made": "Made on {date}", "disclaimer": "Not a medical device."},
                "case": "Case P_00016",
                "truth": "Malignant mass, confirmed by biopsy.",
                "verdict": {"look": "likely", "word": word, "text": "A radiologist should review this first."},
                "findings": [{"n": "1", "look": "likely", "label": word, "meta": "Mass", "score": "75", "why": "Above the 20% alert line."}],
                "genes": {"word": "Higher inherited risk", "text": "BRCA2", "risk": "1", "unknown": "0", "ok": "0"},
                "next": {"head": "Show a doctor soon.", "text": "Highest priority."},
                "figure": figure,
            }
            r = self.client.post("/api/report/download?format=pdf", json=dict(self.imaging_payload(), view=view))
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.headers["content-type"], "application/pdf")
            self.assertIn('filename="ankh-independent-report.pdf"', r.headers["content-disposition"])
            self.assertTrue(r.content.startswith(b"%PDF-"))
            self.assertIn(b"/FontFile2", r.content)  # fonts are embedded
            self.assertGreater(len(r.content), 10_000)
        # The same checks as the HTML file: a bad view is refused, and no view still works.
        r = self.client.post("/api/report/download?format=pdf", json=dict(self.imaging_payload(), view=dict(view, lang="fr")))
        self.assertEqual(r.status_code, 422, r.text)
        r = self.client.post("/api/report/download?format=pdf", json=self.imaging_payload())
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.content.startswith(b"%PDF-"))

    def test_download_escaped_html_and_json(self):
        p = self.imaging_payload()
        p["case_id"] = "<script>alert(1)</script>"
        for format in ["html", "json"]:
            r = self.client.post("/api/report/download?format=" + format, json=p)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertIn("attachment;", r.headers["content-disposition"])
            if format == "html":
                self.assertNotIn("<script>", r.text)
                self.assertIn("&lt;script&gt;", r.text)
                self.assertIn("patient_specific_confirmation: false", r.text)
            else:
                self.assertFalse(
                    r.json()["conclusion"]["patient_specific_confirmation"]
                )

    def test_validation_errors_do_not_echo_uploaded_values(self):
        p = self.imaging_payload()
        p["imaging"]["lesions"][0]["malignancy_probability"] = "SECRET-UPLOADED-VALUE"
        r = self.client.post("/api/report", json=p)
        self.assertNotIn("SECRET-UPLOADED-VALUE", r.text)


@unittest.skipUnless(
    os.environ.get("ANKH_PUBLIC_DEMO_DIR"),
    "Acquire verified examples and set ANKH_PUBLIC_DEMO_DIR",
)
class PublicApiTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["ANKH_PUBLIC_DEMO_DIR"])
        self.client = TestClient(create_app(self.root))
        self.addCleanup(self.client.close)

    def test_three_real_sources_and_unpaired_exports(self):
        for name, count in [("clinvar", 10), ("maf-1", 1), ("maf-2", 2)]:
            r = self.client.get("/api/demo?source=" + name)
            self.assertEqual(r.status_code, 200, r.text)
            demo = r.json()
            g = demo["report"]["genomics"]
            self.assertEqual(len(g["variants"]), count)
            self.assertFalse(
                demo["report"]["conclusion"]["patient_specific_confirmation"]
            )
            self.assertEqual(
                demo["report"]["imaging"]["data_kind"], "synthetic_fixture"
            )
            self.assertNotIn("TCGA-A", json.dumps(g))
            for format in ["json", "html"]:
                r = self.client.post(
                    "/api/report/download?format=" + format, json=demo["request"]
                )
                self.assertEqual(r.status_code, 200, r.text)
                self.assertIn("unpaired_demo", r.text)

    def test_real_clinvar_upload_and_forged_json(self):
        s = MANIFEST["clinvar_subset"]
        raw = (self.root / s["file_name"]).read_bytes()
        r = self.client.post(
            "/api/parse-variants",
            files={"file": ("clinvar_demo.vcf", raw, "text/plain")},
            data={
                "file_format": "VCF",
                "provenance": json.dumps(s),
                "allow_unfiltered": "true",
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        g = r.json()
        self.assertEqual(
            sum(v["clinical_significance"] == "benign" for v in g["variants"]), 5
        )
        g["variants"][0]["clinical_significance"] = "pathogenic"
        r = self.client.post("/api/report", json={"genomics": g})
        self.assertEqual(r.status_code, 422)

    def test_real_somatic_uncertainty_separate(self):
        g = self.client.get("/api/demo").json()["report"]["genomics"]
        v = next(
            x for x in g["variants"] if x["evidence_accession"] == "VariationID:2431091"
        )
        self.assertEqual(v["clinical_significance"], "pathogenic")
        self.assertEqual(
            v["somatic_oncogenicity"]["classification_raw"], "Uncertain_significance"
        )
