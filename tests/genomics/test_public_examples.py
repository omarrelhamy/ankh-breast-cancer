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

    def test_authentic_uncertain_and_conflicting_benchmark(self):
        source = self.manifest['additional_catalogs'][0]
        path = self.root / source['file_name']
        catalog = ClinVarCatalog(path, source)
        g = process_variants(path, source, file_format='VCF', catalog=catalog, allow_unfiltered=True)
        self.assertEqual([v['clinical_significance'] for v in g['variants']], ['uncertain_significance', 'conflicting'])
        self.assertTrue(all(v['interpretation_status'] == 'unresolved' for v in g['variants']))
        self.assertTrue(all(v['gene'].startswith('BRCA2:675') for v in g['variants']))
        self.assertTrue(all(v['review_status'] and v['condition'] for v in g['variants']))
        import jsonschema
        jsonschema.validate(g, json.loads((MANIFEST.parent.parent / 'schemas/genomics.v1.schema.json').read_text()))

    def test_pinned_selection_matches_source_assertions(self):
        from genomics.vcf_reader import read_vcf
        rows, metadata = read_vcf(self.root / self.cv['file_name'])
        self.assertEqual(metadata['reference'], 'GRCh38')
        self.assertEqual(metadata['source'], 'ClinVar')
        self.assertEqual(metadata['fileformat'], self.cv['format_version'])
        self.assertTrue(all(r.quality is None and r.filters == '.' and r.call is None for r in rows))
        selected = {v['variation_id']: v for v in self.manifest['selection']}
        for row in rows:
            expected = selected[row.record_id]
            for key, field in [('GENEINFO', 'gene'), ('CLNSIG', 'classification'), ('CLNDN', 'condition'),
                               ('CLNREVSTAT', 'review_status'), ('ORIGIN', 'reported_origins')]:
                self.assertEqual(row.info[key], expected[field])

    def test_sample_call_json_schema(self):
        from test_sample_calls import SampleCallTests
        import jsonschema
        fixture = SampleCallTests()
        fixture.setUp()
        try:
            fixture.write()
            jsonschema.validate(fixture.run_input(), json.loads((MANIFEST.parent.parent / 'schemas/genomics.v1.schema.json').read_text()))
        finally:
            fixture.doCleanups()

    @unittest.skipUnless(os.environ.get('ANKH_PAIRED_SOURCE_DIR'), 'Paired-source workbooks not acquired')
    def test_paired_source_metadata_overlap(self):
        from genomics.audit_paired_sources import audit
        result = audit(os.environ['ANKH_PAIRED_SOURCE_DIR'])
        self.assertEqual(result['imaged_patients'], 91)
        self.assertEqual(result['label_rows'], 100)
        self.assertEqual(result['labelled_patients_by_modality'], {'MR': 84, 'MG': 1})
        self.assertNotRegex(json.dumps(result), r'TCGA-[A-Z0-9]{2}-[A-Z0-9]{4}')

