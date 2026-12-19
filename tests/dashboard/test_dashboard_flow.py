"""Checks for the single "Analyze case" flow (Dec 2026 dashboard). Inference is a labelled stub."""
import gzip
import os
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from dashboard.app import create_app, local_upload_provenance, to_8bit_rgb
from dashboard.reporting import genomic_sentence

VCF = (b'##fileformat=VCFv4.2\n##reference=GRCh38\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n'
       b'17\t43045712\t.\tA\tG\t50\tPASS\t.\n13\t32315508\t.\tG\tA\t50\t.\t.\n')


def png(image):
    out = BytesIO()
    image.save(out, format='PNG')
    return out.getvalue()


def stub(seen):
    """Synthetic stand-in for the imaging models: records the pixels it was given."""
    def run(path):
        with Image.open(path) as image:
            seen.append(image.convert('L').copy())
            w, h = image.size
        return ({'schema_version': '1.0', 'image': {'path': str(path), 'width': w, 'height': h},
                 'lesions': [], 'summary': {'num_lesions': 0, 'max_malignancy_probability': 0.0,
                 'overall_label': 'no_lesion_detected', 'classifier_threshold': 0.2}},
                {'model': 'stub', 'model_version': 'stub', 'source_accession': 'stub',
                 'data_kind': 'research_output', 'checkpoint_sha256': None})
    return run


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.seen = []
        self.client = TestClient(create_app(imaging_runner=stub(self.seen)))
        self.addCleanup(self.client.close)

    def test_vcf_without_provenance_is_accepted_and_labelled_local(self):
        r = self.client.post('/api/analyze', files={'file': ('mine.vcf', VCF, 'application/octet-stream')},
                             data={'allow_unfiltered': 'true'})
        self.assertEqual(r.status_code, 200, r.text)
        genomics = r.json()['request']['genomics']
        self.assertEqual(genomics['counts']['input'], 2)
        self.assertEqual(genomics['counts']['retained'], 2)
        self.assertEqual(genomics['source']['version'], 'local-upload')
        self.assertIn('no source provenance', genomics['source']['provider'])

    def test_vcf_media_type_with_charset_is_accepted(self):
        # Sample files are served as "text/vcard; charset=utf-8" on Linux.
        r = self.client.post('/api/analyze', files={'file': ('mine.vcf', VCF, 'text/vcard; charset=utf-8')})
        self.assertEqual(r.status_code, 200, r.text)

    def test_gzip_vcf_without_provenance(self):
        r = self.client.post('/api/analyze', files={'file': ('mine.vcf.gz', gzip.compress(VCF), 'application/gzip')})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['request']['genomics']['counts']['retained'], 1)  # FILTER '.' dropped by default

    def test_vcf_problems_have_plain_messages(self):
        no_ref = VCF.replace(b'##reference=GRCh38\n', b'')
        cases = [(b'', 'empty'), (no_ref, '##reference=GRCh38'), (b'hello\n', 'does not look like a VCF')]
        for raw, words in cases:
            r = self.client.post('/api/analyze', files={'file': ('mine.vcf', raw, 'text/plain')})
            self.assertEqual(r.status_code, 422)
            self.assertIn(words, r.json()['detail'])
        r = self.client.post('/api/analyze', files={'file': ('mine.maf', b'x', 'text/plain')})
        self.assertIn('MAF file needs its provenance', r.json()['detail'])

    def test_mammogram_that_is_not_an_image_is_refused_before_the_models(self):
        r = self.client.post('/api/analyze', files={'mammogram': ('scan.jpg', b'not an image', 'image/jpeg')})
        self.assertEqual(r.status_code, 422)
        self.assertIn('not a PNG or JPEG', r.json()['detail'])
        self.assertEqual(self.seen, [])

    def test_16_bit_mammogram_is_scaled_not_clipped(self):
        image = Image.new('I;16', (64, 64))
        image.putdata([round(i * 60000 / 4095) for i in range(64 * 64)])
        self.assertEqual(image.mode, 'I;16')
        r = self.client.post('/api/analyze', files={'mammogram': ('scan.png', png(image), 'image/png')})
        self.assertEqual(r.status_code, 200, r.text)
        pixels = self.seen[0]
        self.assertEqual(pixels.getextrema(), (0, 255))
        self.assertGreater(sum(1 for n in pixels.histogram() if n), 200)  # a clipped copy would be almost all 255

    def test_image_and_vcf_in_one_run(self):
        image = png(Image.new('L', (40, 60), 90))
        r = self.client.post('/api/analyze', files={'mammogram': ('scan.png', image, 'image/png'),
                                                    'file': ('mine.vcf', VCF, 'text/plain')})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertIsNotNone(body['request']['imaging'])
        self.assertIsNotNone(body['request']['genomics'])
        self.assertIsNone(body['report']['integration']['evidence_comparison']['combined_probability'])

    def test_health_reports_imaging_state(self):
        self.assertEqual(self.client.get('/health').json()['imaging_state'], 'ready')
        with TestClient(create_app()) as plain:
            self.assertEqual(plain.get('/health').json()['imaging_state'], 'off')

    def test_samples_folder_can_be_set_without_genomics(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'mammograms').mkdir()
            Image.new('L', (4, 4)).save(Path(tmp) / 'mammograms' / 'a.jpg')
            with patch.dict(os.environ, {'ANKH_SAMPLES_DIR': tmp}):
                with TestClient(create_app()) as client:
                    self.assertEqual(client.get('/api/samples').json(), {'mammograms': ['a.jpg'], 'vcf': [], 'results': []})
                    self.assertEqual(client.get('/api/samples/mammograms/a.jpg').status_code, 200)

    def test_helpers(self):
        self.assertEqual(to_8bit_rgb(Image.new('L', (2, 2))).mode, 'RGB')
        self.assertEqual(local_upload_provenance(VCF, 'x.vcf')['reference_build'], 'GRCh38')
        self.assertIn('no variant file', genomic_sentence({}))
        self.assertEqual(genomic_sentence({'benign': 2, 'pathogenic': 1}),
                         'Genomic variant classifications: 2 benign, 1 pathogenic. '
                         'Conflicting and uncertain classifications remain unresolved.')


if __name__ == '__main__':
    unittest.main()
