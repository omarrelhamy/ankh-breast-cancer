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
        weight = self.root/'weight.pt';weight.write_bytes(b'synthetic-checkpoint-fixture')
        self.config = {'model_version':'synthetic-test-release', 'device':'cpu',
            'detector':{'path':'weight.pt','sha256':hashlib.sha256(weight.read_bytes()).hexdigest()},
            'classifier':{'path':'weight.pt','sha256':hashlib.sha256(weight.read_bytes()).hexdigest()}}
        self.path = self.root/'config.json';self.path.write_text(json.dumps(self.config))

    def test_hash_and_relative_path(self):
        r = release_config(self.path)
        self.assertEqual(Path(r['detector']['path']).resolve(), (self.root/'weight.pt').resolve())
        (self.root/'weight.pt').write_bytes(b'altered')
        with self.assertRaisesRegex(ValueError,'hash mismatch'):release_config(self.path)

    def test_invalid_settings_rejected(self):
        for settings in [{'proposal_floor':.9,'retained_confidence':.05}, {'imgsz':1536}, {'classifier_threshold':True}]:
            self.path.write_text(json.dumps(dict(self.config,pipeline=settings)))
            with self.assertRaises(ValueError):release_config(self.path)

    def test_selected_threshold_and_retention_do_not_change_training_source(self):
        calls = []
        class FakePipeline:
            def __init__(self,*args,**kwargs):calls.append(kwargs)
            def predict(self,path):
                return {'schema_version':'1.0','image':{'path':'private-input','width':100,'height':100},
                    'lesions':[{'id':1,'detection_confidence':.08,'malignancy_probability':.4,'label':'malignant'},
                               {'id':2,'detection_confidence':.04,'malignancy_probability':.9,'label':'malignant'}],
                    'summary':{}}, None
        module = types.ModuleType('vision.pipeline');module.MammogramPipeline=FakePipeline
        with patch.dict(os.environ,{'ANKH_IMAGING_CONFIG':str(self.path)}), patch.dict('sys.modules',{'vision.pipeline':module}):
            runner = LocalInference()
            result, source = runner(self.root/'synthetic.png')
        self.assertEqual(calls[0]['det_conf'],.01)
        self.assertEqual(calls[0]['imgsz'],1024)
        self.assertEqual(runner.pipe.threshold,.36)
        self.assertEqual(len(result['lesions']),1)
        self.assertEqual(result['summary']['max_malignancy_probability'],.4)
        self.assertEqual(result['image']['path'],'temporary-upload')
        self.assertEqual(len(source['pipeline_config_sha256']),64)
