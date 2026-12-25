"""Boundary and end-to-end tests. Synthetic inference is always labelled."""

import gzip
import json
import os
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from PIL import Image
from dashboard.app import create_app, MANIFEST
from dashboard.demo import imaging_fixture
from dashboard.reporting import compare, narrative
from genomics.integration import freeze
from genomics.pipeline import process_variants
from test_api import VCF, provenance

HEAD = b'##fileformat=VCFv4.2\n##reference=GRCh38\n##FORMAT=<ID=GT,Number=1,Type=String,Description="GT">\n##FORMAT=<ID=AD,Number=R,Type=Integer,Description="AD">\n##FORMAT=<ID=PL,Number=G,Type=Integer,Description="PL">\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tPRIVATE-SAMPLE-ID\n'
MULTI = HEAD + b'17\t100\t.\tA\tG,C\t50\tPASS\t.\tGT:AD:PL\t1|2:10,8,7:99,20,10,20,0,10\n'


class FinalTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(create_app())
        self.addCleanup(self.client.close)

    def test_samples_empty_without_demo_folder_and_unknown_names_refused(self):
        self.assertEqual(self.client.get('/api/samples').json(), {'mammograms': [], 'vcf': [], 'results': []})
        self.assertEqual(self.client.get('/api/samples/vcf/profiles.json').status_code, 404)
        self.assertEqual(self.client.get('/api/samples/other/x.jpg').status_code, 404)

    def upload(self, raw=VCF, **fields):
        return self.client.post(
            '/api/parse-variants',
            files={'file': ('input.vcf.gz', raw, 'application/gzip')},
            data={'file_format': 'VCF', 'provenance': json.dumps(provenance(raw)), 'allow_complex': 'true', **fields},
        )

    def test_compressed_multiallelic_preserves_original_call_and_no_identifier(self):
        raw = gzip.compress(MULTI)
        r = self.upload(raw)
        self.assertEqual(r.status_code, 200, r.text)
        g = r.json()
        self.assertEqual(g['counts']['retained'], 2)
        for i, v in enumerate(g['variants'], 1):
            self.assertEqual(v['sample_call']['genotype'], '1|2')
            self.assertEqual(v['sample_call']['selected_alt_index'], i)
            self.assertEqual(v['sample_call']['AD'], [10, 8, 7])
            self.assertEqual(len(v['sample_call']['PL']), 6)
        r = self.client.post('/api/report', json={'genomics': freeze(g)})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn('PRIVATE-SAMPLE-ID', r.text)
        self.assertEqual(r.json()['genomics']['variants'][1]['sample_call']['genotype'], '1|2')

    def test_nonselected_alt_and_no_call_do_not_become_carrier(self):
        for gt, count in [(b'0|2', 1), (b'.|2', 0), (b'0|0', 0)]:
            r = self.upload(MULTI.replace(b'1|2:', gt + b':'))
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.json()['counts']['retained'], count)

    def test_structural_interval_and_breakend_unresolved(self):
        for alt, info in [(b'<DEL>', b'END=200;SVTYPE=DEL'), (b'A]2:300]', b'SVTYPE=BND')]:
            raw = VCF.replace(b'\tG\t', b'\t' + alt + b'\t').replace(b'PASS\t.', b'PASS\t' + info)
            r = self.upload(raw)
            self.assertEqual(r.status_code, 200, r.text)
            g = r.json()
            self.assertEqual(g['variants'][0]['interpretation_status'], 'unresolved')
            self.assertEqual(g['variants'][0]['variant_type'], 'structural')
            report = self.client.post('/api/report', json={'genomics': g})
            self.assertEqual(report.status_code, 200, report.text)
            self.assertIsNone(report.json()['integration']['evidence_comparison']['combined_probability'])

    def test_invalid_structural_genotypes_and_gzip_fail_closed(self):
        cases = [
            VCF.replace(b'\tG\t', b'\t<DEL>\t'),
            VCF.replace(b'\tG\t', b'\t<NON_REF>\t'),
            MULTI.replace(b'1|2:', b'1|3:'),
            MULTI.replace(b'1|2:', b'1/2/2:'),
            MULTI.replace(b'10,8,7:', b'10,8:'),
            gzip.compress(VCF)[:-7],
        ]
        for raw in cases:
            self.assertEqual(self.upload(raw).status_code, 422)

    def test_forged_call_state_rejected(self):
        g = self.upload(MULTI).json()
        g['variants'][0]['sample_call']['genotype'] = '0|0'
        self.assertEqual(self.client.post('/api/report', json={'genomics': g}).status_code, 422)

    def test_simultaneous_upload_with_labelled_stub_and_cleanup(self):
        seen = []

        def stub(path):
            seen.append(path)
            self.assertTrue(path.exists())
            value, source = imaging_fixture()
            return value, source

        client = TestClient(create_app(imaging_runner=stub))
        self.addCleanup(client.close)
        data = BytesIO()
        image, _ = imaging_fixture()
        Image.new('L', (image['image']['width'], image['image']['height'])).save(data, format='PNG')
        r = client.post(
            '/api/analyze',
            files={'mammogram': ('scan.png', data.getvalue(), 'image/png'), 'file': ('sample.vcf', VCF, 'text/plain')},
            data={'provenance': json.dumps(provenance())},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(seen[0].exists())
        value = r.json()
        self.assertEqual(value['report']['imaging']['data_kind'], 'synthetic_fixture')
        self.assertEqual(value['report']['integration']['schema_version'], 'ankh.multimodal.v1')
        self.assertEqual(value['report']['linkage_status'], 'unpaired_demo')
        self.assertNotIn('ankh-image-', r.text)
        self.assertTrue(value['preview'].startswith('data:image/png;base64,'))
        for fmt in ('html', 'json'):
            out = client.post('/api/report/download?format=' + fmt, json=value['request'])
            self.assertEqual(out.status_code, 200, out.text)
            self.assertIn('Inherited susceptibility', out.text)

    def test_spot_explanations_travel_beside_the_report(self):
        value, source = imaging_fixture()
        explain = [
            {'type': 'mass', 'size_px': [10, 12], 'probabilities': {'benign': 0.5, 'malignant': 0.3, 'normal': 0.2}}
            for _ in value['lesions']
        ]
        client = TestClient(create_app(imaging_runner=lambda path: (value, dict(source, explain=explain))))
        self.addCleanup(client.close)
        data = BytesIO()
        Image.new('L', (value['image']['width'], value['image']['height'])).save(data, format='PNG')
        r = client.post('/api/analyze', files={'mammogram': ('scan.png', data.getvalue(), 'image/png')})
        self.assertEqual(r.status_code, 200, r.text)
        out = r.json()
        self.assertEqual(out['explain'], explain)
        self.assertNotIn('explain', out['request']['imaging_provenance'])
        self.assertNotIn('explain', out['report']['imaging']['provenance'])

    def test_outlines_fill_the_segmentation_block(self):
        value, source = imaging_fixture()
        w, h = value['image']['width'], value['image']['height']
        poly = [[0, 0], [w / 2, 0], [w / 4, h / 2]]
        explain = [{'type': 'mass', 'size_px': [10, 12], 'probabilities': None, 'outline': poly}]
        seg = {'status': 'available', 'polygons': [poly], 'model_version': 'synthetic-unet'}
        client = TestClient(
            create_app(imaging_runner=lambda path: (value, dict(source, explain=explain, segmentation=seg)))
        )
        self.addCleanup(client.close)
        data = BytesIO()
        Image.new('L', (w, h)).save(data, format='PNG')
        r = client.post('/api/analyze', files={'mammogram': ('scan.png', data.getvalue(), 'image/png')})
        self.assertEqual(r.status_code, 200, r.text)
        out = r.json()
        self.assertEqual(out['report']['integration']['segmentation'], seg)
        self.assertNotIn('segmentation', out['request']['imaging_provenance'])
        html = client.post('/api/report/download?format=html', json=out['request'])
        self.assertEqual(html.status_code, 200, html.text)

    def test_joint_failure_removes_temporary_image(self):
        seen = []

        def fail(path):
            seen.append(path)
            raise RuntimeError('PRIVATE-OPERATOR-DETAIL')

        client = TestClient(create_app(imaging_runner=fail))
        self.addCleanup(client.close)
        out = BytesIO()
        Image.new('L', (10, 10)).save(out, format='PNG')
        r = client.post('/api/analyze', files={'mammogram': ('scan.png', out.getvalue(), 'image/png')})
        self.assertEqual(r.status_code, 503)
        self.assertNotIn('PRIVATE-OPERATOR-DETAIL', r.text)
        self.assertFalse(seen[0].exists())
        r = client.post('/api/analyze', files={'mammogram': ('scan.png', b'invalid', 'image/png')})
        self.assertEqual(r.status_code, 422)

    def test_simultaneous_missing_and_unconfigured_failures(self):
        self.assertEqual(self.client.post('/api/analyze').status_code, 422)
        r = self.client.post('/api/analyze', files={'mammogram': ('scan.png', b'invalid', 'image/png')})
        self.assertEqual(r.status_code, 503)
        r = self.client.post(
            '/api/analyze',
            files={'file': ('sample.vcf', VCF, 'text/plain')},
            data={'provenance': json.dumps(provenance())},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIsNone(r.json()['report']['imaging'])

    def test_segmentation_contract_and_missing_status(self):
        image, source = imaging_fixture()
        payload = {
            'imaging': image,
            'imaging_provenance': source,
            'segmentation': {
                'status': 'available',
                'model_version': 'synthetic-polygon',
                'polygons': [[[1, 1], [20, 1], [20, 20]]],
            },
        }
        r = self.client.post('/api/report', json=payload)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['integration']['segmentation'], payload['segmentation'])
        payload['segmentation']['polygons'][0][0] = [-1, 0]
        self.assertEqual(self.client.post('/api/report', json=payload).status_code, 422)
        self.assertEqual(self.client.get('/api/schema').json()['$id'], 'urn:ankh:multimodal:v1')

    def test_comparison_conflicting_risk_does_not_confirm_malignancy(self):
        r = compare(
            None, {'variants': [{'clinical_significance': 'conflicting'}, {'clinical_significance': 'pathogenic'}]}
        )
        self.assertEqual(r['conflicting_variant_count'], 1)
        self.assertFalse(r['subtype_confirmation'])
        self.assertIsNone(r['combined_probability'])

    def test_auth_and_nonlocal_host_guard(self):
        with patch.dict(os.environ, {'ANKH_ALLOWED_HOSTS': 'ankh.example'}):
            with self.assertRaises(ValueError):
                create_app()
        with patch.dict(os.environ, {'ANKH_ACCESS_TOKEN': 'test-token'}):
            client = TestClient(create_app())
            self.addCleanup(client.close)
            self.assertEqual(client.get('/').status_code, 401)
            self.assertEqual(client.get('/', auth=('research', 'test-token')).status_code, 200)
            self.assertEqual(client.get('/health').status_code, 200)

    def test_llm_constrained_and_failure_fallback(self):
        comparison = compare(None, None)
        with patch.dict(
            os.environ,
            {'ANKH_LLM_URL': 'https://example.test/chat', 'ANKH_LLM_MODEL': 'test', 'ANKH_LLM_API_KEY': 'secret'},
        ):
            requests = []

            def provider(req):
                requests.append(json.loads(req.content))
                return httpx.Response(
                    200,
                    json={
                        'choices': [
                            {'message': {'content': json.dumps({'order': ['imaging', 'genomics', 'limits', 'scope']})}}
                        ]
                    },
                )

            with httpx.Client(transport=httpx.MockTransport(provider)) as client:
                result = narrative(comparison, client=client)
            self.assertEqual(result['mode'], 'llm_constrained_synthesis')
            self.assertNotIn('case_id', json.dumps(requests))

            def unsafe(req):
                return httpx.Response(200, json={'choices': [{'message': {'content': '{"diagnosis":"confirmed"}'}}]})

            with httpx.Client(transport=httpx.MockTransport(unsafe)) as client:
                result = narrative(comparison, client=client)
            self.assertEqual(result['mode'], 'deterministic_fallback')
            self.assertNotIn('diagnosis', result['text'])


@unittest.skipUnless(os.getenv('ANKH_FINAL_EXAMPLES'), 'Archived authentic examples not configured')
class ArchivedPublicTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ['ANKH_FINAL_EXAMPLES'])
        self.client = TestClient(create_app(self.root))
        self.addCleanup(self.client.close)

    def test_authentic_clinvar_uncertainty_giab_seqc2_and_tcga_envelopes(self):
        names = [
            'ClinVar.integration.json',
            'ClinVar-uncertainty.integration.json',
            'GIAB.integration.json',
            'GIAB-reference20.integration.json',
            'SEQC2-high_only.integration.json',
            'ae4e23d8-78a4-474f-9ccb-4242fff41438.integration.json',
            '2fbe34fd-cea9-4d4e-90f3-2f7afc54c5c6.integration.json',
        ]
        for name in names:
            g = json.loads((self.root / name).read_text())
            r = self.client.post('/api/report', json={'genomics': g})
            self.assertEqual(r.status_code, 200, (name, r.text))
            self.assertFalse(r.json()['subtype_validation']['patient_linkage_verified'])
            self.assertEqual(len(r.json()['genomics']['variants']), len(g['genomics']['variants']))
            self.assertEqual(r.json()['integration']['genomics']['input_source']['sha256'], g['input_source']['sha256'])

    def test_real_clinvar_five_plus_five_and_uncertainty_upload(self):
        for source in [MANIFEST['clinvar_subset']] + MANIFEST.get('additional_catalogs', []):
            raw = (self.root / source['file_name']).read_bytes()
            r = self.client.post(
                '/api/parse-variants',
                files={'file': ('catalog.vcf', raw, 'text/plain')},
                data={'provenance': json.dumps(source), 'file_format': 'VCF', 'allow_unfiltered': 'true'},
            )
            self.assertEqual(r.status_code, 200, r.text)
            g = r.json()
            if source == MANIFEST['clinvar_subset']:
                self.assertEqual(sum(v['clinical_significance'] == 'benign' for v in g['variants']), 5)
                self.assertEqual(
                    sum(v['clinical_significance'] in ('pathogenic', 'likely_pathogenic') for v in g['variants']), 5
                )
            r = self.client.post('/api/report', json={'genomics': g})
            self.assertEqual(r.status_code, 200, r.text)

    def test_joint_authentic_clinvar_with_synthetic_imaging(self):
        source = MANIFEST['clinvar_subset']
        raw = (self.root / source['file_name']).read_bytes()
        value, prov = imaging_fixture()
        client = TestClient(create_app(self.root, imaging_runner=lambda path: (value, prov)))
        self.addCleanup(client.close)
        image = BytesIO()
        Image.new('L', (value['image']['width'], value['image']['height'])).save(image, format='PNG')
        r = client.post(
            '/api/analyze',
            files={
                'mammogram': ('synthetic.png', image.getvalue(), 'image/png'),
                'file': ('clinvar_demo.vcf', raw, 'text/plain'),
            },
            data={'provenance': json.dumps(source), 'allow_unfiltered': 'true'},
        )
        self.assertEqual(r.status_code, 200, r.text)
        report = r.json()['report']
        self.assertEqual(report['imaging']['data_kind'], 'synthetic_fixture')
        self.assertEqual(
            report['integration']['evidence_comparison']['genomic_classifications'],
            {'benign': 5, 'likely_pathogenic': 3, 'pathogenic': 2},
        )
        self.assertFalse(report['subtype_validation']['patient_linkage_verified'])

    def test_archived_route_with_synthetic_presentation_fixture(self):
        import shutil

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = MANIFEST['clinvar_subset']
            shutil.copyfile(self.root / source['file_name'], root / source['file_name'])
            client = TestClient(create_app(root))
            self.addCleanup(client.close)
            self.assertEqual(client.get('/api/demo?source=archived-clinvar').status_code, 503)
            archive = root / 'archived-imaging'
            archive.mkdir()
            image, prov = imaging_fixture()
            (archive / 'imaging.json').write_text(json.dumps(image))
            (archive / 'imaging-provenance.json').write_text(json.dumps(prov))
            Image.new('L', (image['image']['width'], image['image']['height'])).save(archive / 'preview.jpg')
            r = client.get('/api/demo?source=archived-clinvar')
            self.assertEqual(r.status_code, 200, r.text)
            self.assertFalse(r.json()['report']['conclusion']['patient_specific_confirmation'])
            self.assertEqual(r.json()['report']['imaging']['provenance']['input_kind'], 'synthetic_fixture')
            with patch('dashboard.app.MAX_JSON', 2):
                self.assertEqual(client.get('/api/demo?source=archived-clinvar').status_code, 422)
