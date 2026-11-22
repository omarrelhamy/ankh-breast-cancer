"""Run with ANKH_PUBLIC_DEMO_DIR after verified acquisition; never uses fabricated real fixtures."""
import json
import os
from pathlib import Path
import unittest
from genomics.pipeline import ClinVarCatalog, process_variants, sha256
from genomics.report_builder import build_report
from genomics.acquire_public_demo import MANIFEST


@unittest.skipUnless(os.environ.get('ANKH_PUBLIC_DEMO_DIR'), 'Public source files not acquired: set ANKH_PUBLIC_DEMO_DIR')
class PublicExamplesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ['ANKH_PUBLIC_DEMO_DIR'])
        cls.manifest = json.loads(MANIFEST.read_text())
        cls.cv = cls.manifest['clinvar_subset']
        cls.catalog = ClinVarCatalog(cls.root / cls.cv['file_name'], cls.cv)

    def test_ten_real_variant_interpretations(self):
        g = process_variants(self.root / self.cv['file_name'], self.cv, file_format='VCF', catalog=self.catalog, allow_unfiltered=True)
        self.assertEqual(g['counts']['input'], 10)
        self.assertEqual(sum(v['clinical_significance'] in ('benign', 'likely_benign') for v in g['variants']), 5)
        self.assertEqual(sum(v['clinical_significance'] in ('pathogenic', 'likely_pathogenic') for v in g['variants']), 5)
        self.assertTrue(all(v['evidence_source'] and v['condition'] and v['review_status'] for v in g['variants']))
        self.assertFalse(build_report(None, g)['conclusion']['patient_specific_confirmation'])

    def test_genuine_gdc_masked_somatic_mafs(self):
        total = 0
        for source in self.manifest['gdc_mafs']:
            path = self.root / source['file_name']
            self.assertEqual(sha256(path), source['sha256'])
            g = process_variants(path, source, file_format='MAF', catalog=self.catalog, allow_unfiltered=True)
            self.assertTrue(g['variants'])
            self.assertEqual(g['sample_type'], 'somatic')
            self.assertTrue(all(v['clinical_significance'] == 'unavailable' for v in g['variants']))
            self.assertNotRegex(json.dumps(g), r'TCGA-[A-Z0-9]{2}-[A-Z0-9]{4}')
            self.assertNotIn('sample_id', json.dumps(g))
            total += g['counts']['input']
        self.assertEqual(total, 3)

    def test_no_match_is_unavailable(self):
        self.assertIsNone(self.catalog.lookup('GRCh38', '17', 1, 'A', 'G'))
        for key in self.catalog.index:
            build, chrom, pos, ref, alt = key
            self.assertIsNotNone(self.catalog.lookup(build, chrom, pos, ref, alt))
            self.assertIsNone(self.catalog.lookup(build, chrom, pos, alt, ref))

    def test_somatic_and_germline_classifications_kept_separate(self):
        evidence = next(v for v in self.catalog.index.values() if v['evidence_accession'] == 'VariationID:2431091')
        self.assertEqual(evidence['clinical_significance'], 'pathogenic')
        self.assertEqual(evidence['somatic_oncogenicity']['classification_raw'], 'Uncertain_significance')
        self.assertEqual(evidence['evidence_context'], 'germline_classification_not_somatic_oncogenicity')

    def test_json_schema(self):
        import jsonschema
        schema = json.loads((MANIFEST.parent.parent / 'schemas/genomics.v1.schema.json').read_text())
        for s in [self.cv] + self.manifest['gdc_mafs']:
            g = process_variants(self.root / s['file_name'], s, file_format=s['file_format'], catalog=self.catalog, allow_unfiltered=True)
            jsonschema.validate(g, schema)
