"""Deterministic report tests on synthetic, never-patient data."""
import unittest
from genomics.report_builder import ReportError, build_report

IMAGING = {"model": "YOLOv8s + EfficientNet-B4", "malignancy_probability": 0.67}
VARIANT = {
    "chromosome": "17", "position": 10000, "ref": "A", "alt": "G",
    "reference_build": "GRCh38", "clinical_significance": "unavailable",
    "evidence_source": None, "warning": "synthetic variant only",
}
SOURCE = {"source_accession": "synthetic_demo_only", "reference_build": "GRCh38",
          "provider": "synthetic", "download_url": "synthetic://test", "version": "1",
          "format_version": "VCFv4.2", "sha256": "a" * 64, "retrieved_at": "2026-11-22",
          "access": "synthetic", "file_format": "VCF", "sample_type": "synthetic"}
GENOMIC = {"source_accession": "synthetic_demo_only", "reference_build": "GRCh38",
           "source": SOURCE, "variants": [VARIANT]}



class ReportBuilderTests(unittest.TestCase):
    def test_unpaired_combined(self):
        report = build_report(IMAGING, GENOMIC)
        self.assertEqual(report["linkage_status"], "unpaired_demo")
        self.assertFalse(report["conclusion"]["patient_specific_confirmation"])
        self.assertIn("unpaired", report["conclusion"]["disclaimer"])

    def test_genomics_alone(self):
        self.assertIsNone(build_report(None, GENOMIC)["imaging"])

    def test_imaging_alone(self):
        self.assertIsNone(build_report(IMAGING, None)["genomics"])

    def test_no_data_rejected(self):
        with self.assertRaises(ReportError):
            build_report(None, None)

    def test_invalid_probability(self):
        with self.assertRaises(ReportError):
            build_report({"model": "example", "malignancy_probability": 1.5}, GENOMIC)

    def test_fake_classification_rejected(self):
        bad = dict(VARIANT, clinical_significance="malignant")
        with self.assertRaises(ReportError):
            build_report(IMAGING, dict(GENOMIC, variants=[bad]))

    def test_pathogenic_requires_reviewed_evidence(self):
        bad = dict(VARIANT, clinical_significance="pathogenic")
        with self.assertRaises(ReportError):
            build_report(IMAGING, dict(GENOMIC, variants=[bad]))

    def test_unpaired_even_if_both_streams_supplied(self):
        r = build_report(IMAGING, GENOMIC, case_id="synthetic-001")
        self.assertEqual(r["case_id"], "synthetic-001")
        self.assertFalse(r["conclusion"]["patient_specific_confirmation"])

    def test_wrong_build_rejected(self):
        with self.assertRaises(ReportError):
            build_report(IMAGING, dict(GENOMIC, reference_build="GRCh37"))

    def test_vus_stays_unresolved(self):
        variant = dict(VARIANT, clinical_significance="uncertain_significance",
                       evidence_source="synthetic-test-only", condition="test condition",
                       review_status="synthetic-review", evidence_provenance=SOURCE)
        r = build_report(IMAGING, dict(GENOMIC, variants=[variant]))
        self.assertEqual(r["genomics"]["variants"][0]["clinical_significance"], "uncertain_significance")


if __name__ == "__main__":
    unittest.main()
