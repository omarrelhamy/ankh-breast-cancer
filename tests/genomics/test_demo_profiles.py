"""Simulated demo profiles: unit test on a synthetic subset; real run with ANKH_PUBLIC_DEMO_DIR."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from genomics.demo_profiles import build
from genomics.pipeline import ClinVarCatalog, process_variants

SIGS = ["Benign"] * 5 + ["Pathogenic", "Likely_pathogenic", "Pathogenic", "Likely_pathogenic", "Pathogenic"]


def fake_subset(path):
    lines = ["##fileformat=VCFv4.1", "##reference=GRCh38", "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO"]
    for i, sig in enumerate(SIGS):
        lines.append(f"17\t{43000000 + i}\t{1000 + i}\tA\tG\t.\t.\tCLNSIG={sig};GENEINFO=BRCA1:672")
    path.write_text("\n".join(lines) + "\n")


class DemoProfileTests(unittest.TestCase):
    def test_build_writes_ten_labelled_synthetic_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            subset = Path(tmp) / "subset.vcf"
            fake_subset(subset)
            profiles = build(subset, Path(tmp) / "out")
            self.assertEqual([p["group"] for p in profiles], ["benign"] * 5 + ["pathogenic"] * 5)
            text = (Path(tmp) / "out" / "pathogenic_profile_01.vcf").read_text()
            self.assertIn("not a patient", text)
            self.assertTrue(text.rstrip().endswith("GT\t0/1"))
            meta = json.loads((Path(tmp) / "out" / "profiles.json").read_text())
            self.assertTrue(all(p["provenance"]["access"] == "synthetic" for p in meta["profiles"]))
            own = json.loads((Path(tmp) / "out" / "pathogenic_profile_01.provenance.json").read_text())
            self.assertEqual(own, profiles[5]["provenance"])


@unittest.skipUnless(os.environ.get('ANKH_PUBLIC_DEMO_DIR'), 'Public source files not acquired: set ANKH_PUBLIC_DEMO_DIR')
class DemoProfilesOnRealClinVar(unittest.TestCase):
    def test_each_profile_reports_its_clinvar_class(self):
        from genomics.acquire_public_demo import MANIFEST
        root = Path(os.environ['ANKH_PUBLIC_DEMO_DIR'])
        cv = json.loads(MANIFEST.read_text())['clinvar_subset']
        catalog = ClinVarCatalog(root / cv['file_name'], cv)
        with tempfile.TemporaryDirectory() as tmp:
            for p in build(root / cv['file_name'], Path(tmp) / "profiles"):
                g = process_variants(Path(tmp) / "profiles" / p["file"], p["provenance"], file_format="VCF",
                                     catalog=catalog, allow_unfiltered=True)
                self.assertEqual(g['counts']['input'], 1)
                expected = ("benign", "likely_benign") if p["group"] == "benign" else ("pathogenic", "likely_pathogenic")
                self.assertIn(g['variants'][0]['clinical_significance'], expected)


if __name__ == '__main__':
    unittest.main()
