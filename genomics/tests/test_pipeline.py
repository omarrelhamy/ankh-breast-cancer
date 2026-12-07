"""Explicitly synthetic adversarial fixtures; genuine examples tested separately."""
import copy
import gzip
import json
from pathlib import Path
import tempfile
import unittest
from genomics.io_utils import text_lines
from genomics.vcf_reader import parse_vcf, VCFError
from genomics.maf_reader import parse_maf, MAFError
from genomics.pipeline import (ClinVarCatalog, GenomicsError, process_variants, normalize,
                               research_summary, sha256, significance)
from genomics.report_builder import adapt_imaging_v1, build_report, ReportError
HEADER = '##fileformat=VCFv4.2\n##reference=GRCh38\n##source=ClinVar\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n'
ROW = '17\t100\t123\tA\tG\t.\tPASS\tCLNSIG=Pathogenic;CLNDN=test_condition;CLNREVSTAT=reviewed_by_expert_panel;GENEINFO=TP53:7157\n'


def provenance(path, fmt='VCF', **overrides):
    p = {'source_accession': 'synthetic-fixture', 'provider': 'synthetic', 'download_url': 'synthetic://fixture',
         'version': 'synthetic-v1', 'format_version': 'VCFv4.2' if fmt == 'VCF' else 'gdc-1.0.0',
         'reference_build': 'GRCh38', 'sha256': sha256(path), 'retrieved_at': '2026-11-22T00:00:00Z',
         'access': 'synthetic', 'file_format': fmt, 'sample_type': 'unknown' if fmt == 'VCF' else 'somatic'}
    p.update(overrides)
    return p


class PipelineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'synthetic.vcf'
        self.path.write_text(HEADER + ROW)

    def run_input(self, **kw):
        return process_variants(self.path, provenance(self.path), file_format='VCF', **kw)

    def test_untrusted_info_does_not_classify(self):
        v = self.run_input()['variants'][0]
        self.assertEqual(v['clinical_significance'], 'unavailable')
        self.assertIsNone(v['gene'])

    def test_missing_provenance(self):
        with self.assertRaisesRegex(GenomicsError, 'provenance'):
            process_variants(self.path, {}, file_format='VCF')

    def test_changed_hash(self):
        p = provenance(self.path)
        self.path.write_text(HEADER)
        with self.assertRaisesRegex(GenomicsError, 'SHA256'):
            process_variants(self.path, p, file_format='VCF')

    def test_unsupported_format(self):
        with self.assertRaisesRegex(GenomicsError, 'Unsupported format'):
            process_variants(self.path, {}, file_format='BCF')

    def test_assembly_mismatch(self):
        with self.assertRaisesRegex(GenomicsError, 'assembly'):
            process_variants(self.path, provenance(self.path, reference_build='GRCh37'), file_format='VCF')

    def test_gzip_and_corruption(self):
        data = gzip.compress(self.path.read_bytes())
        self.path.write_bytes(data)
        self.assertEqual(len(parse_vcf(self.path)), 1)
        self.path.write_bytes(data[:-5])
        with self.assertRaises(VCFError):
            parse_vcf(self.path)

    def test_decompression_budget(self):
        self.path.write_bytes(gzip.compress(b'A' * 10000))
        with self.assertRaisesRegex(ValueError, 'limit'):
            list(text_lines(self.path, max_bytes=1000))

    def test_filters(self):
        self.path.write_text(HEADER + ROW.replace('\tPASS\t', '\tLowQual\t'))
        self.assertEqual(self.run_input(allow_unfiltered=True)['counts']['excluded'], {'failed_filter': 1})
        self.path.write_text(HEADER + ROW.replace('\tPASS\t', '\t.\t'))
        self.assertEqual(self.run_input()['counts']['retained'], 0)
        self.assertEqual(self.run_input(allow_unfiltered=True)['counts']['retained'], 1)

    def test_invalid_vcf_shapes(self):
        cases = [HEADER.rstrip() + '\tFORMAT\tSYNTHETIC\n' + ROW.rstrip() + '\tGT\t0/1\n',
                 HEADER + ROW.rstrip() + '\tEXTRA\n',
                 HEADER + ROW.rstrip() + ';CLNSIG=Benign\n',
                 (HEADER + ROW).replace('VCFv4.2', 'VCFv4.9')]
        cases.extend(HEADER + ROW.replace('G\t.\t', 'G\t' + q + '\t') for q in ('nan', 'inf', '-1'))
        cases.extend(HEADER + ROW.replace('\tG\t', '\t' + a + '\t') for a in ('.', '*', '<DEL>', 'A'))
        for case in cases:
            with self.subTest(case=case):
                self.path.write_text(case)
                with self.assertRaises(VCFError):
                    parse_vcf(self.path)

    def test_minimal_normalization(self):
        self.assertEqual(normalize('chr17', 100, 'TAC', 'TGC'), ('17', 101, 'A', 'G'))
        self.assertEqual(normalize('17', 100, 'AA', 'A'), ('17', 100, 'AA', 'A'))
        with self.assertRaises(GenomicsError):
            normalize('GL0001', 1, 'A', 'G')

    def test_uncertainty(self):
        for raw, expected in [('Conflicting_classifications_of_pathogenicity', 'conflicting'),
                              ('Uncertain_significance', 'uncertain_significance'),
                              ('Pathogenic/Likely_pathogenic', 'uncertain_significance'),
                              ('Benign', 'benign'), ('risk_factor', 'uncertain_significance')]:
            self.assertEqual(significance(raw), expected)

    def test_synthetic_catalog_rejected(self):
        with self.assertRaisesRegex(GenomicsError, 'official'):
            ClinVarCatalog(self.path, provenance(self.path))

    def test_untrusted_gene_filter(self):
        self.assertEqual(self.run_input(genes=['TP53'])['counts']['retained'], 0)

    def test_report_provenance(self):
        g = self.run_input()
        del g['source']
        with self.assertRaises(ReportError):
            build_report(None, g)

    def test_summary_unpaired_and_copy(self):
        g = self.run_input()
        self.assertIn('not a benign/malignant patient diagnosis', research_summary(g))
        r = build_report(None, g)
        self.assertFalse(r['conclusion']['patient_specific_confirmation'])
        r['genomics']['variants'].clear()
        self.assertEqual(len(g['variants']), 1)

    def test_imaging_adapter(self):
        original = {'schema_version': '1.0', 'image': {},
                    'lesions': [{'bbox_xyxy': [0, 1, 10, 20], 'detection_confidence': .7, 'malignancy_probability': .6}],
                    'summary': {'num_lesions': 1, 'max_malignancy_probability': .6}}
        backup = copy.deepcopy(original)
        adapted = adapt_imaging_v1(original, model='test model')
        self.assertEqual(original, backup)
        self.assertEqual(adapted['original_output'], original)
        self.assertEqual(build_report(adapted, self.run_input())['linkage_status'], 'unpaired_demo')

    def test_no_detection_or_inconsistent_imaging(self):
        original = {'schema_version': '1.0', 'lesions': [], 'summary': {'num_lesions': 0, 'max_malignancy_probability': 0}}
        self.assertNotIn('malignancy_probability', adapt_imaging_v1(original, model='test'))
        original['summary']['max_malignancy_probability'] = .8
        with self.assertRaises(ReportError):
            adapt_imaging_v1(original, model='test')

    def test_maf_invalid_alleles(self):
        from test_maf_reader import HEADER as MH, ROW as MR
        for row in (MR.replace('\tA\tG\t', '\tA\t<DEL>\t'), MR.replace('\tSNP\t', '\tDNP\t')):
            self.path.write_text(MH + row)
            with self.assertRaises(MAFError):
                parse_maf(self.path)

    def test_maf_indel_preserved(self):
        from test_maf_reader import HEADER as MH, ROW as MR
        row = MR.replace('\tA\tG\t', '\tA\t-\t').replace('\tSNP\t', '\tDEL\t')
        self.path.write_text('#version gdc-1.0.0\n' + MH + row)
        g = process_variants(self.path, provenance(self.path, 'MAF'), file_format='MAF', allow_unfiltered=True)
        self.assertEqual(g['variants'][0]['normalization'], 'maf_indel_preserved_no_vcf_anchor')
        self.assertEqual(g['variants'][0]['clinical_significance'], 'unavailable')
        self.assertNotIn('sample_id', json.dumps(g))

    def test_reader_closes_input_on_rejection(self):
        from unittest.mock import patch
        for reader, target in [(parse_maf, 'genomics.maf_reader.text_lines'), (parse_vcf, 'genomics.vcf_reader.text_lines')]:
            state = []
            def lines(path):
                try:
                    yield 'invalid\theader\n'
                    yield 'invalid\trow\n'
                finally:
                    state.append('closed')
            with patch(target, lines):
                with self.assertRaises(ValueError):
                    reader(self.path)
            self.assertEqual(state, ['closed'])

    def test_forged_clinvar_provenance_rejected(self):
        p = provenance(self.path, provider='ClinVar', access='open',
                       download_url='https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/clinvar_20261115.vcf.gz')
        with self.assertRaisesRegex(GenomicsError, 'registered'):
            ClinVarCatalog(self.path, p)
