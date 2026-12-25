"""Protect selected release thresholds and fail before loading altered checkpoints."""

import hashlib
import json
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch
from dashboard.inference import LocalInference, release_config


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        weight = self.root / 'weight.pt'
        weight.write_bytes(b'synthetic-checkpoint-fixture')
        self.config = {
            'model_version': 'synthetic-test-release',
            'device': 'cpu',
            'detector': {'path': 'weight.pt', 'sha256': hashlib.sha256(weight.read_bytes()).hexdigest()},
            'classifier': {'path': 'weight.pt', 'sha256': hashlib.sha256(weight.read_bytes()).hexdigest()},
        }
        self.path = self.root / 'config.json'
        self.path.write_text(json.dumps(self.config))

    def test_hash_and_relative_path(self):
        r = release_config(self.path)
        self.assertEqual(Path(r['detector']['path']).resolve(), (self.root / 'weight.pt').resolve())
        (self.root / 'weight.pt').write_bytes(b'altered')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            release_config(self.path)

    def test_invalid_settings_rejected(self):
        for settings in [
            {'proposal_floor': 0.9, 'retained_confidence': 0.05},
            {'imgsz': 1536},
            {'classifier_threshold': True},
        ]:
            self.path.write_text(json.dumps(dict(self.config, pipeline=settings)))
            with self.assertRaises(ValueError):
                release_config(self.path)

    def test_selected_threshold_and_retention_do_not_change_training_source(self):
        calls = []

        class FakePipeline:
            def __init__(self, *args, **kwargs):
                calls.append(kwargs)

            def predict(self, path):
                return {
                    'schema_version': '1.0',
                    'image': {'path': 'private-input', 'width': 100, 'height': 100},
                    'lesions': [
                        {'id': 1, 'detection_confidence': 0.08, 'malignancy_probability': 0.4, 'label': 'malignant'},
                        {'id': 2, 'detection_confidence': 0.04, 'malignancy_probability': 0.9, 'label': 'malignant'},
                    ],
                    'summary': {},
                }, None

        module = types.ModuleType('vision.pipeline')
        module.MammogramPipeline = FakePipeline
        with (
            patch.dict(os.environ, {'ANKH_IMAGING_CONFIG': str(self.path)}),
            patch.dict('sys.modules', {'vision.pipeline': module}),
        ):
            runner = LocalInference()
            result, source = runner(self.root / 'synthetic.png')
        self.assertEqual(calls[0]['det_conf'], 0.01)
        self.assertEqual(calls[0]['imgsz'], 1024)
        self.assertEqual(runner.pipe.threshold, 0.36)
        self.assertEqual(len(result['lesions']), 1)
        self.assertEqual(result['summary']['max_malignancy_probability'], 0.4)
        self.assertEqual(result['image']['path'], 'temporary-upload')
        self.assertEqual(len(source['pipeline_config_sha256']), 64)


class MergedReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        digest = {}
        for name in ('mass.pt', 'calc.pt', 'b4.pt'):
            (self.root / name).write_bytes(name.encode())
            digest[name] = hashlib.sha256(name.encode()).hexdigest()
        self.config = {
            'model_version': 'synthetic-merged',
            'system': 'merged',
            'device': 'cpu',
            'mass_detector': {'path': 'mass.pt', 'sha256': digest['mass.pt']},
            'calc_detector': {'path': 'calc.pt', 'sha256': digest['calc.pt']},
            'classifier': {'path': 'b4.pt', 'sha256': digest['b4.pt']},
            'pipeline': {'classifier_threshold': 0.1976},
        }
        self.path = self.root / 'config.json'
        self.path.write_text(json.dumps(self.config))

    def test_all_three_hashes_checked(self):
        r = release_config(self.path)
        self.assertEqual(r['pipeline'], {'classifier_threshold': 0.1976, 'conf': 0.10, 'max_lesions': 10})
        (self.root / 'calc.pt').write_bytes(b'altered')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            release_config(self.path)

    def test_bad_settings_rejected(self):
        for settings in [{'imgsz': 1024}, {'classifier_threshold': 1.5}, {'max_lesions': 0}]:
            self.path.write_text(json.dumps(dict(self.config, pipeline=settings)))
            with self.assertRaises(ValueError):
                release_config(self.path)
        self.path.write_text(json.dumps(dict(self.config, system='other')))
        with self.assertRaisesRegex(ValueError, 'Unknown'):
            release_config(self.path)

    def test_runner_uses_merged_system(self):
        calls = []

        class FakeSystem:
            def __init__(self, *args, **kwargs):
                calls.append((args, kwargs))

            def predict(self, path):
                return {
                    'schema_version': '1.0',
                    'image': {'path': 'x', 'width': 100, 'height': 100},
                    'lesions': [
                        {'id': 1, 'detection_confidence': 0.5, 'malignancy_probability': 0.3, 'label': 'malignant'}
                    ],
                    'summary': {},
                }, None

        module = types.ModuleType('vision.system')
        module.MergedSystem = FakeSystem
        with (
            patch.dict(os.environ, {'ANKH_IMAGING_CONFIG': str(self.path)}),
            patch.dict('sys.modules', {'vision.system': module}),
        ):
            runner = LocalInference()
            result, source = runner(self.root / 'synthetic.png')
        self.assertEqual(calls[0][0][3], 0.1976)
        self.assertEqual(result['summary']['overall_label'], 'malignant_suspected')
        self.assertEqual(source['detector_sha256'], self.config['mass_detector']['sha256'])


class SegmenterReleaseTests(MergedReleaseTests):
    """Optional outline model: hash-checked, and its polygons travel beside the report."""

    def setUp(self):
        super().setUp()
        (self.root / 'unet.pt').write_bytes(b'unet')
        self.config['segmenter'] = {
            'path': 'unet.pt',
            'sha256': hashlib.sha256(b'unet').hexdigest(),
            'model_version': 'synthetic-unet',
        }
        self.path.write_text(json.dumps(self.config))

    def test_segmenter_hash_and_version_checked(self):
        release_config(self.path)
        bad = dict(self.config, segmenter=dict(self.config['segmenter'], model_version=''))
        self.path.write_text(json.dumps(bad))
        with self.assertRaisesRegex(ValueError, 'model_version'):
            release_config(self.path)
        self.path.write_text(json.dumps(self.config))
        (self.root / 'unet.pt').write_bytes(b'altered')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            release_config(self.path)

    def test_outlines_become_segmentation_block(self):
        calls = []

        class FakeSystem:
            calc = object()

            def __init__(self, *args, **kwargs):
                calls.append(kwargs)

            def predict(self, path, details):
                details.append(
                    {'type': 'mass', 'size_px': [5, 5], 'probabilities': None, 'outline': [[1, 1], [5, 1], [3, 5]]}
                )
                return {
                    'schema_version': '1.0',
                    'image': {'path': 'x', 'width': 100, 'height': 100},
                    'lesions': [
                        {'id': 1, 'detection_confidence': 0.5, 'malignancy_probability': 0.3, 'label': 'malignant'}
                    ],
                    'summary': {},
                }, None

        module = types.ModuleType('vision.system')
        module.MergedSystem = FakeSystem
        with (
            patch.dict(os.environ, {'ANKH_IMAGING_CONFIG': str(self.path)}),
            patch.dict('sys.modules', {'vision.system': module}),
        ):
            runner = LocalInference()
            result, source = runner(self.root / 'synthetic.png')
        self.assertTrue(calls[0]['segmenter'].endswith('unet.pt'))
        self.assertEqual(
            source['segmentation'],
            {'status': 'available', 'polygons': [[[1, 1], [5, 1], [3, 5]]], 'model_version': 'synthetic-unet'},
        )
