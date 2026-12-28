import tempfile
import unittest
from pathlib import Path
import pysam
from genomics.prepare_sample_vcf import prepare
from genomics.pipeline import sha256


class PrepareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'test.vcf'
        self.path.write_text(
            '##fileformat=VCFv4.2\n##contig=<ID=1,length=10>\n##FORMAT=<ID=GT,Number=1,Type=String,Description="GT">\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tA\tB\n1\t2\t.\tA\tG,T\t30\tPASS\t.\tGT\t1/2\t0/0\n'
        )

    def run_input(self, sample='A', **kw):
        p = {
            'source_accession': 'synthetic',
            'provider': 'synthetic',
            'download_url': 'synthetic://test',
            'version': '1',
            'format_version': 'VCFv4.2',
            'reference_build': 'GRCh38',
            'sha256': sha256(self.path),
            'retrieved_at': '2026-11-24',
            'access': 'synthetic',
            'file_format': 'VCF',
            'sample_type': 'synthetic',
        }
        return prepare(self.path, p, sample=sample, **kw)

    def test_decomposition(self):
        r = self.run_input()
        self.assertEqual(r['decomposed_records'], 2)
        self.assertEqual(r['genomics']['counts']['retained'], 2)

    def test_explicit_selection(self):
        self.assertEqual(self.run_input('B')['genomics']['counts']['excluded'], {'reference_only': 2})

    def test_missing_sample(self):
        with self.assertRaises(ValueError):
            self.run_input('C')

    def test_reference_mismatch(self):
        f = Path(self.tmp.name) / 'ref.fa'
        f.write_text('>1\nCCCCCCCCCC\n')
        pysam.faidx(str(f))
        with self.assertRaises(Exception):
            self.run_input(reference=f)

    def test_reference_validated(self):
        f = Path(self.tmp.name) / 'ref.fa'
        f.write_text('>1\nAAAAAAAAAA\n')
        pysam.faidx(str(f))
        self.assertEqual(self.run_input(reference=f)['normalization'], 'reference_checked_left_aligned')

    def test_budget_disclosed(self):
        self.assertEqual(self.run_input(max_records=1)['rejected_records'], {'processing_budget_exceeded': 1})


class RealBenchmarkTests(unittest.TestCase):
    @unittest.skipUnless(__import__('os').environ.get('ANKH_HTS_DATA'), 'GIAB source not acquired')
    def test_real_benchmark_and_schema(self):
        import os, json, jsonschema
        from genomics.verify_giab import verify

        root = Path(os.environ['ANKH_HTS_DATA'])
        r = verify(root)
        self.assertEqual(r['input_records'], 27939)
        self.assertEqual(r['original_biallelic_gt_comparison']['agree'], 958)
        self.assertEqual(r['original_biallelic_gt_comparison']['disagree'], 0)
        report = json.loads((root / 'HG002.processing.json').read_text())
        schema = json.loads(
            (Path(__file__).resolve().parents[2] / 'src/genomics/schemas/preprocessing.v1.schema.json').read_text()
        )
        jsonschema.validate(report, schema)


class ArchiveDownloadTests(unittest.TestCase):
    def test_archive_fallback_preserves_hash_checks(self):
        import hashlib, io
        from unittest.mock import patch
        from urllib.error import HTTPError
        from genomics.acquire_public_demo import download

        content = b'pinned-byte-fixture'
        url = 'https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/clinvar_20261115.vcf.gz'
        source = {
            'provider': 'ClinVar',
            'download_url': url,
            'file_name': 'test.gz',
            'sha256': hashlib.sha256(content).hexdigest(),
            'md5': hashlib.md5(content).hexdigest(),
        }
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch(
                'genomics.acquire_public_demo.urlopen',
                side_effect=[HTTPError(url, 404, 'gone', None, None), io.BytesIO(content)],
            ) as request,
        ):
            self.assertEqual(download(source, tmp).read_bytes(), content)
            self.assertEqual(
                request.call_args.args[0],
                'https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/archive_2.0/2026/clinvar_20261115.vcf.gz',
            )


class AdditionalAcceptanceTests(unittest.TestCase):
    setUp = PrepareTests.setUp
    run_input = PrepareTests.run_input

    def test_multiallelic_ad_pl_known_projection(self):
        text = (
            self.path.read_text()
            .replace(
                '#CHROM',
                '##FORMAT=<ID=AD,Number=R,Type=Integer,Description="Depth">\n##FORMAT=<ID=PL,Number=G,Type=Integer,Description="Likelihood">\n#CHROM',
            )
            .replace('\tGT\t1/2\t0/0', '\tGT:AD:PL\t1/2:10,4,6:0,10,20,30,40,50\t0/0:10,0,0:0,10,20,30,40,50')
        )
        self.path.write_text(text)
        rows = self.run_input()['genomics']['variants']
        self.assertEqual([r['sample_call']['AD'] for r in rows], [[10, 4], [10, 6]])
        self.assertEqual([r['sample_call']['PL'] for r in rows], [[0, 10, 20], [0, 30, 50]])
        self.assertEqual([r['sample_call']['genotype'] for r in rows], ['1/0', '0/1'])


class ReferencePrefixAcceptanceTests(unittest.TestCase):
    @unittest.skipUnless(__import__('os').environ.get('ANKH_HTS_DATA'), 'Real reference source not configured')
    def test_real_reference_prefix(self):
        import os
        from genomics.verify_reference_prefix import verify

        result = verify(os.environ['ANKH_HTS_DATA'])
        self.assertTrue(all(v == 20 for v in result['counts'].values()))


class SEQC2AcceptanceTests(unittest.TestCase):
    @unittest.skipUnless(__import__('os').environ.get('ANKH_HTS_DATA'), 'SEQC2 source not configured')
    def test_real_nonstandard_filter_is_not_silently_passed(self):
        import os
        from genomics.verify_seqc2 import verify

        result = verify(os.environ['ANKH_HTS_DATA'])
        self.assertEqual(result['pysam_parsed_records'], 1625)
        self.assertEqual(result['ankh_status'], 'whole_file_rejected')
        self.assertEqual(result['error'], 'Invalid FILTER value')


class FinalIntegrationTests(unittest.TestCase):
    def root(self):
        import os

        if not os.environ.get('ANKH_HTS_DATA'):
            self.skipTest('Real source data unavailable')
        return Path(os.environ['ANKH_HTS_DATA'])

    def test_confidence_policies_real_source(self):
        from genomics.seqc2_policy import process

        for policy, n in [('high_only', 1467), ('high_and_medium', 1625)]:
            r = process(self.root() / 'SEQC2-indel.vcf.gz', policy=policy)
            self.assertEqual(r['genomics']['counts']['retained'], n)
            self.assertTrue(all(v['source_filter'].startswith('PASS;') for v in r['genomics']['variants']))

    def test_unregistered_source_rejected(self):
        from genomics.seqc2_policy import process

        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'fake.vcf'
            p.write_text('fake bytes')
            with self.assertRaises(ValueError):
                process(p, policy='high_only')

    def test_frozen_real_workflows(self):
        from genomics.final_acceptance import run

        r = run(self.root())
        self.assertEqual(len(r['results']), 8)

    def test_assembly_mismatch_rejected(self):
        import json
        from genomics.integration import freeze

        payload = json.loads((self.root() / 'HG002.processing.json').read_text())
        payload['input_source']['reference_build'] = 'GRCh37'
        with self.assertRaises(ValueError):
            freeze(payload)

    def test_stable_identifier_and_no_subtype(self):
        import json
        from genomics.integration import freeze

        result = freeze(json.loads((self.root() / 'clinvar_demo.genomics.json').read_text()))
        self.assertTrue(result['genomics']['variants'][0]['normalized_variant_id'].startswith('GRCh38:'))
        self.assertEqual(result['subtype_validation']['status'], 'not_evaluable')
        self.assertFalse(result['patient_specific_confirmation'])
