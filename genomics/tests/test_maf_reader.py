"""Synthetic MAF tests. No clinical sample data."""
from pathlib import Path
import tempfile
import unittest
from genomics.maf_reader import MAFError, parse_maf

HEADER = "\t".join(("Hugo_Symbol", "Chromosome", "Start_Position", "End_Position",
                    "Reference_Allele", "Tumor_Seq_Allele2", "Variant_Classification",
                    "Variant_Type", "Tumor_Sample_Barcode", "NCBI_Build")) + "\n"
ROW = "BRCA1\t17\t12345\t12345\tA\tG\tMissense_Mutation\tSNP\tSYNTHETIC_001\tGRCh38\n"


class MAFReaderTests(unittest.TestCase):
    def parse(self, data, **kwargs):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "synthetic.maf"
            path.write_text(data, encoding="utf-8")
            return parse_maf(path, **kwargs)

    def test_valid_record(self):
        rows = self.parse("#version 2.4\n" + HEADER + ROW)
        self.assertEqual(rows[0].gene, "BRCA1")
        self.assertEqual(rows[0].sample_id, "SYNTHETIC_001")
        self.assertNotIn("diagnosis", rows[0].to_dict())

    def test_missing_columns(self):
        with self.assertRaisesRegex(MAFError, "Missing MAF columns"):
            self.parse("Hugo_Symbol\tChromosome\nBRCA1\t17\n")

    def test_duplicate_header(self):
        with self.assertRaisesRegex(MAFError, "duplicated"):
            self.parse(HEADER.rstrip("\n") + "\tChromosome\n" + ROW.rstrip("\n") + "\t17\n")

    def test_invalid_position(self):
        with self.assertRaisesRegex(MAFError, "invalid coordinate"):
            self.parse(HEADER + ROW.replace("\t12345\t12345\t", "\t12346\t12345\t"))

    def test_missing_allele(self):
        with self.assertRaisesRegex(MAFError, "empty required"):
            self.parse(HEADER + ROW.replace("\tA\tG\t", "\tA\t.\t"))

    def test_record_limit(self):
        with self.assertRaisesRegex(MAFError, "record limit"):
            self.parse(HEADER + ROW * 2, max_records=1)

    def test_empty_input(self):
        with self.assertRaises(MAFError):
            self.parse("")
