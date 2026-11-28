"""Operator-mounted, hash-checked imaging release; training code stays unchanged."""
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import threading

DEFAULT_PIPELINE = {
    'proposal_floor': 0.01, 'retained_confidence': 0.05, 'classifier_threshold': 0.36,
    'imgsz': 1024, 'crop_pad': 0.10, 'max_lesions': 10,
}


def release_config(path):
    config = json.loads(Path(path).read_text())
    if not isinstance(config.get('model_version'), str) or not 1 <= len(config['model_version']) <= 200:
        raise ValueError('Server model version is required')
    settings = dict(DEFAULT_PIPELINE)
    supplied = config.get('pipeline', {})
    if not isinstance(supplied, dict) or set(supplied) - set(settings):
        raise ValueError('Unsupported imaging release settings')
    settings.update(supplied)
    for name in ('proposal_floor', 'retained_confidence', 'classifier_threshold', 'crop_pad'):
        value = settings[name]
        if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError('Invalid imaging release probability/margin')
    if settings['retained_confidence'] < settings['proposal_floor']:
        raise ValueError('Retention confidence must be >= proposal floor')
    if settings['imgsz'] != 1024 or type(settings['max_lesions']) is not int or not 1 <= settings['max_lesions'] <= 100:
        raise ValueError('Expected 1024-pixel detector and bounded lesion count')
    for name in ('detector', 'classifier'):
        item = config[name]
        location = Path(item['path']).expanduser()
        if not location.is_absolute():
            location = Path(path).resolve().parent / location
        with location.open('rb') as checkpoint:
            digest = hashlib.file_digest(checkpoint, 'sha256').hexdigest()
        if digest != item['sha256']:
            raise ValueError('Server checkpoint hash mismatch')
        item['path'] = str(location.resolve())
    config['pipeline'] = settings
    return config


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
                config = release_config(self.config_path)
                from vision.pipeline import MammogramPipeline
                settings = config['pipeline']
                self.pipe = MammogramPipeline(config['detector']['path'], config['classifier']['path'],
                    device=config.get('device', 'cpu'), det_conf=settings['proposal_floor'],
                    imgsz=settings['imgsz'], crop_pad=settings['crop_pad'], max_lesions=settings['max_lesions'])
                # Deployment threshold changes the inference instance only, never the checkpoint.
                self.pipe.threshold = settings['classifier_threshold']
                self.settings = settings
                self.provenance = {'model': 'YOLOv8s + EfficientNet-B4', 'model_version': config['model_version'],
                    'source_accession': 'temporary-upload-inference', 'data_kind': 'research_output',
                    'checkpoint_sha256': config['classifier']['sha256'], 'detector_sha256': config['detector']['sha256'],
                    'pipeline_config_sha256': hashlib.sha256(Path(self.config_path).read_bytes()).hexdigest()}
            result, _ = self.pipe.predict(path)
            result = copy.deepcopy(result)
            result['lesions'] = [v for v in result['lesions'] if v['detection_confidence'] >= self.settings['retained_confidence']]
            lesions = result['lesions']
            for rank, lesion in enumerate(lesions, 1):
                lesion['id'] = rank
            result['summary'].update(num_lesions=len(lesions),
                max_malignancy_probability=max((v['malignancy_probability'] for v in lesions), default=0.0),
                overall_label='no_lesion_detected' if not lesions else 'malignant_suspected' if any(v['label']=='malignant' for v in lesions) else 'benign',
                classifier_threshold=self.settings['classifier_threshold'])
            result['image']['path'] = 'temporary-upload'
            return result, dict(self.provenance)
