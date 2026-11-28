"""Synthetic call semantics, independent of clinical annotation."""
import gzip
import json
from pathlib import Path
import tempfile
import unittest

from genomics.vcf_reader import read_vcf, VCFError
from genomics.pipeline import process_variants, GenomicsError
from test_pipeline import provenance

FIELDS = {'GT': ('1', 'String'), 'DP': ('1', 'Integer'), 'GQ': ('1', 'Integer'),
          'AD': ('R', 'Integer'), 'PL': ('G', 'Integer'), 'PS': ('1', 'Integer'), 'FT': ('1', 'String')}
HEADER = '##fileformat=VCFv4.2\n##reference=GRCh38\n' + ''.join(
    f'##FORMAT=<ID={k},Number={n},Type={t},Description="Synthetic, test">\n'
    for k, (n, t) in FIELDS.items()) + '#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tPRIVATE_SAMPLE\n'


class SampleCallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'call.vcf'

    def write(self, value='0/1:30:50:15,15:50,0,50:100:PASS', keys='GT:DP:GQ:AD:PL:PS:FT', qual='60', filt='PASS'):
        self.path.write_text(HEADER + f'17\t100\t.\tA\tG\t{qual}\t{filt}\t.\t{keys}\t{value}\n')

    def run_input(self, **kw):
        return process_variants(self.path, provenance(self.path), file_format='VCF', **kw)

    def test_phased_haploid_and_homozygous_alt(self):
        for gt in ['0/1', '1|0', '1/1', '1']:
            with self.subTest(gt=gt):
                self.write(gt, 'GT')
                call = self.run_input()['variants'][0]['sample_call']
                self.assertEqual(call['state'], 'alternate_present')
                self.assertEqual(call['phased'], '|' in gt)
                self.assertEqual(call['ploidy'], 1 if gt == '1' else 2)

    def test_reference_and_missing_calls_are_excluded(self):
        for gt, reason in [('0/0', 'reference_only'), ('0', 'reference_only'), ('.', 'no_call'), ('./.', 'no_call'), ('1/.', 'no_call')]:
            self.write(gt, 'GT')
            self.assertEqual(self.run_input()['counts']['excluded'], {reason: 1})

    def test_quality_thresholds_and_missing_fields(self):
        self.write()
        self.assertEqual(self.run_input(min_qual=60, min_dp=30, min_gq=50)['counts']['retained'], 1)
        for kw, reason in [({'min_qual': 61}, 'qual'), ({'min_dp': 31}, 'dp'), ({'min_gq': 51}, 'gq')]:
            self.assertEqual(self.run_input(**kw)['counts']['excluded'], {'missing_or_low_' + reason: 1})
        self.write('0/1', 'GT', qual='.')
        self.assertEqual(self.run_input(min_dp=1)['counts']['retained'], 0)
        self.assertEqual(self.run_input(min_qual=1)['counts']['retained'], 0)
        self.assertEqual(self.run_input(min_gq=1)['counts']['retained'], 0)

    def test_no_clinical_or_identity_inference(self):
        self.write()
        out = self.run_input()
        self.assertNotIn('PRIVATE_SAMPLE', json.dumps(out))
        self.assertEqual(out['variants'][0]['clinical_significance'], 'unavailable')
        self.assertEqual(out['sample_type'], 'unknown')

    def test_format_types_cardinality_and_indices(self):
        for value, keys in [('0/2', 'GT'), ('0/1/1', 'GT'), ('0/1:-1', 'GT:DP'),
                            ('0/1:nan', 'GT:GQ'), ('0/1:1,2,3', 'GT:AD'),
                            ('1:0,1,2', 'GT:PL'), ('0/1:0,1', 'GT:PL'),
                            ('0/1:3', 'GT:UNKNOWN'), ('0/1:', 'GT:DP'),
                            ('0/1:3:3', 'GT:DP:DP'), ('0/1:3:3', 'GT:DP')]:
            with self.subTest(value=value, keys=keys):
                self.write(value, keys)
                with self.assertRaises(VCFError):
                    self.run_input()

    def test_missing_or_wrong_format_declaration(self):
        self.write()
        original = self.path.read_text()
        for content in [original.replace('ID=DP,Number=1', 'ID=DP,Number=R'),
                        '\n'.join(l for l in original.split('\n') if not l.startswith('##FORMAT=<ID=GT,'))]:
            self.path.write_text(content)
            with self.assertRaises(VCFError):
                self.run_input()

    def test_sample_filter_cannot_be_overridden_by_site_filter(self):
        for ft in ['LowQual', '.']:
            self.write('0/1:' + ft, 'GT:FT')
            self.assertEqual(self.run_input(allow_unfiltered=True)['counts']['excluded'], {'sample_filter_not_pass': 1})

    def test_invalid_filter_combinations(self):
        for filt in ['PASS;LowQual', 'LowQual;LowQual', '0', ';LowQual']:
            self.write(filt=filt)
            with self.assertRaises(VCFError):
                self.run_input()

    def test_multi_sample_rejected_and_low_level_opt_in(self):
        self.write()
        with self.assertRaises(VCFError):
            read_vcf(self.path)
        self.path.write_text(self.path.read_text().replace('PRIVATE_SAMPLE\n', 'PRIVATE_SAMPLE\tSECOND\n'))
        with self.assertRaises(VCFError):
            self.run_input()

    def test_gzip_call_and_trailing_missing_values(self):
        self.write('0/1:20', 'GT:DP:GQ')
        self.path.write_bytes(gzip.compress(self.path.read_bytes()))
        self.assertIsNone(self.run_input()['variants'][0]['sample_call']['GQ'])

    def test_invalid_quality_policy(self):
        self.write()
        for value in [-1, True, float('nan'), 2.5]:
            with self.assertRaises(GenomicsError):
                self.run_input(min_dp=value)

    def test_subtype_confirmation_cannot_be_injected(self):
        from genomics.report_builder import build_report
        self.write()
        genomic = self.run_input()
        genomic['subtype'] = 'Basal'
        genomic['patient_linkage_verified'] = True
        out = build_report({'model': 'synthetic', 'malignancy_probability': .99, 'subtype': 'Basal'}, genomic)
        self.assertEqual(out['subtype_validation']['status'], 'not_evaluable')
        self.assertIsNone(out['subtype_validation']['subtype'])
        self.assertFalse(out['conclusion']['patient_specific_confirmation'])
