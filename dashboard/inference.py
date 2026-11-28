"""Optional frozen model adapter. Weights are operator mounted, never uploaded."""
import hashlib
import json
import os
from pathlib import Path
import sys
import threading


class LocalInference:
    def __init__(self):
        self.lock = threading.Lock()
        self.pipe = None
        self.config_path = os.getenv('ANKH_IMAGING_CONFIG')

    @property
    def configured(self):
        return bool(self.config_path)

    def __call__(self, path):
        if not self.configured:
            raise RuntimeError('imaging_not_configured')
        with self.lock:
            if self.pipe is None:
                config = json.loads(Path(self.config_path).read_text())
                for name in ('detector', 'classifier'):
                    location = Path(config[name]['path'])
                    with location.open('rb') as checkpoint:
                        digest = hashlib.file_digest(checkpoint, 'sha256').hexdigest()
                    if digest != config[name]['sha256']:
                        raise ValueError('Server checkpoint hash mismatch')
                # Existing vision files use local imports; preserve their implementation.
                sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vision'))
                from vision.pipeline import MammogramPipeline
                self.pipe = MammogramPipeline(config['detector']['path'], config['classifier']['path'],
                                              device=config.get('device', 'cpu'), imgsz=1024)
                self.provenance = {'model': 'YOLOv8s + EfficientNet-B4', 'model_version': config['model_version'],
                    'source_accession': 'temporary-upload-inference', 'data_kind': 'research_output',
                    'checkpoint_sha256': config['classifier']['sha256'], 'detector_sha256': config['detector']['sha256']}
            result, _ = self.pipe.predict(path)
            result['image']['path'] = 'temporary-upload'  # no server path or original filename
            return result, dict(self.provenance)
