"""Parser tests use explicitly synthetic, non-patient records."""
from pathlib import Path
import tempfile
import unittest
from genomics.vcf_reader import VCFError, parse_vcf

HEADER = "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"


class VCFReaderTests(unittest.TestCase):
    def parse(self, value: str):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "synthetic.vcf"
            path.write_text(value, encoding="utf-8")
            return parse_vcf(path)

    def test_valid_record_preserves_info_not_diagnosis(self):
        row = "1\t1234\trsTest\tA\tG\t52\tPASS\tCLNSIG=uncertain_significance;TEST=synthetic\n"
        out = self.parse(HEADER + row)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0].position, 1234)
        self.assertEqual(out[0].info["CLNSIG"], "uncertain_significance")
        self.assertNotIn("diagnosis", out[0].to_dict())

    def test_missing_header_rejected(self):
        with self.assertRaises(VCFError):
            self.parse("1\t1234\t.\tA\tG\t.\tPASS\t.\n")

    def test_multiple_alternates_rejected(self):
        with self.assertRaisesRegex(VCFError, "unsupported"):
            self.parse(HEADER + "1\t1234\t.\tA\tG,C\t.\tPASS\t.\n")

    def test_structural_variant_rejected(self):
        with self.assertRaisesRegex(VCFError, "structural"):
            self.parse(HEADER + "1\t1234\t.\tA\t<DEL>\t.\tPASS\t.\n")

    def test_bad_position_rejected(self):
        with self.assertRaisesRegex(VCFError, "invalid position"):
            self.parse(HEADER + "1\t0\t.\tA\tG\t.\tPASS\t.\n")

    def test_empty_file_rejected(self):
        with self.assertRaises(VCFError):
            self.parse("")


if __name__ == "__main__":
    unittest.main()
