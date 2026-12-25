"""Load the configured imaging release (checkpoint hashes checked) and run it on one image."""

import copy
import hashlib
import json
import math
import os
from pathlib import Path
import threading

DEFAULT_PIPELINE = {
    'proposal_floor': 0.01,
    'retained_confidence': 0.05,
    'classifier_threshold': 0.36,
    'imgsz': 1024,
    'crop_pad': 0.10,
    'max_lesions': 10,
}
# Final system (Phase 4 frozen, Phase 5 tested): 1536 masses + tiled calcifications + 3-class B4.
MERGED_PIPELINE = {'classifier_threshold': 0.1976, 'conf': 0.10, 'max_lesions': 10}
MERGED_CHECKPOINTS = ('mass_detector', 'calc_detector', 'classifier')


def _checked_path(item, config_path):
    location = Path(item['path']).expanduser()
    if not location.is_absolute():
        location = Path(config_path).resolve().parent / location
    with location.open('rb') as checkpoint:
        digest = hashlib.file_digest(checkpoint, 'sha256').hexdigest()
    if digest != item['sha256']:
        raise ValueError('Server checkpoint hash mismatch')
    item['path'] = str(location.resolve())


def _merged_config(config, path):
    settings = dict(MERGED_PIPELINE)
    supplied = config.get('pipeline', {})
    if not isinstance(supplied, dict) or set(supplied) - set(settings):
        raise ValueError('Unsupported imaging release settings')
    settings.update(supplied)
    for name in ('classifier_threshold', 'conf'):
        value = settings[name]
        if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError('Invalid imaging release probability')
    if type(settings['max_lesions']) is not int or not 1 <= settings['max_lesions'] <= 100:
        raise ValueError('Expected a bounded lesion count')
    for name in MERGED_CHECKPOINTS:
        _checked_path(config[name], path)
    if 'segmenter' in config:
        # Optional outline model: hash-checked like the others; never changes boxes or scores.
        seg = config['segmenter']
        if (
            not isinstance(seg, dict)
            or not isinstance(seg.get('model_version'), str)
            or not 1 <= len(seg['model_version']) <= 200
        ):
            raise ValueError('Segmenter needs path, sha256 and model_version')
        _checked_path(seg, path)
    config['pipeline'] = settings
    return config


def release_config(path):
    config = json.loads(Path(path).read_text())
    if not isinstance(config.get('model_version'), str) or not 1 <= len(config['model_version']) <= 200:
        raise ValueError('Server model version is required')
    if config.get('system', 'single') == 'merged':
        return _merged_config(config, path)
    if config.get('system', 'single') != 'single':
        raise ValueError('Unknown imaging system')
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
        _checked_path(config[name], path)
    config['pipeline'] = settings
    return config


class LocalInference:
    def __init__(self):
        self.lock = threading.Lock()
        self.pipe = None
        self.error = None
        self.loading = False
        self.config_path = os.getenv('ANKH_IMAGING_CONFIG')

    @property
    def configured(self):
        return bool(self.config_path)

    @property
    def state(self):
        """off | idle (loads on first upload) | loading | ready | failed — shown by /health."""
        if not self.configured:
            return 'off'
        if self.pipe is not None:
            return 'ready'
        if self.error:
            return 'failed'
        return 'loading' if self.loading else 'idle'

    def warm_up(self):
        """Load the models in a background thread so the first upload does not wait a minute."""
        if not self.configured or self.pipe is not None:
            return
        self.loading = True

        def run():
            try:
                with self.lock:
                    self._load()
            except Exception as exc:  # reported through /health; the upload shows the error again
                self.error = str(exc)[:200] or type(exc).__name__
            finally:
                self.loading = False

        threading.Thread(target=run, name='ankh-model-warmup', daemon=True).start()

    def __call__(self, path):
        if not self.configured:
            raise RuntimeError('imaging_not_configured')
        with self.lock:
            self.loading = self.pipe is None
            try:
                self._load()
            except Exception as exc:
                self.error = str(exc)[:200] or type(exc).__name__
                raise
            finally:
                self.loading = False
            return self._predict(path)

    def _load(self):
        if self.pipe is None:
            config = release_config(self.config_path)
            settings = config['pipeline']
            if config.get('system') == 'merged':
                from vision.system import MergedSystem

                self.pipe = MergedSystem(
                    config['mass_detector']['path'],
                    config['calc_detector']['path'],
                    config['classifier']['path'],
                    settings['classifier_threshold'],
                    device=config.get('device', 'cpu'),
                    conf=settings['conf'],
                    max_lesions=settings['max_lesions'],
                    segmenter=config['segmenter']['path'] if 'segmenter' in config else None,
                )
                self.segmenter_version = config['segmenter']['model_version'] if 'segmenter' in config else None
                model, detector = 'YOLOv8s 1536 + YOLOv8s tiles + EfficientNet-B4 (3-class)', 'mass_detector'
                # The frozen system already keeps only boxes >= conf; nothing more to drop.
                settings = dict(settings, retained_confidence=settings['conf'])
            else:
                from vision.pipeline import MammogramPipeline

                self.pipe = MammogramPipeline(
                    config['detector']['path'],
                    config['classifier']['path'],
                    device=config.get('device', 'cpu'),
                    det_conf=settings['proposal_floor'],
                    imgsz=settings['imgsz'],
                    crop_pad=settings['crop_pad'],
                    max_lesions=settings['max_lesions'],
                )
                model, detector = 'YOLOv8s + EfficientNet-B4', 'detector'
            # Deployment threshold changes the inference instance only, never the checkpoint.
            self.pipe.threshold = settings['classifier_threshold']
            self.settings = settings
            # Schema 1.0 has one detector hash; the config hash covers every checkpoint hash.
            self.provenance = {
                'model': model,
                'model_version': config['model_version'],
                'source_accession': 'temporary-upload-inference',
                'data_kind': 'research_output',
                'checkpoint_sha256': config['classifier']['sha256'],
                'detector_sha256': config[detector]['sha256'],
                'pipeline_config_sha256': hashlib.sha256(Path(self.config_path).read_bytes()).hexdigest(),
            }
            self.error = None

    def _predict(self, path):
        details = [] if hasattr(self.pipe, 'calc') else None  # only the merged system explains spots
        result, _ = self.pipe.predict(path, details) if details is not None else self.pipe.predict(path)
        result = copy.deepcopy(result)
        keep = [
            i
            for i, v in enumerate(result['lesions'])
            if v['detection_confidence'] >= self.settings['retained_confidence']
        ]
        result['lesions'] = [result['lesions'][i] for i in keep]
        lesions = result['lesions']
        for rank, lesion in enumerate(lesions, 1):
            lesion['id'] = rank
        result['summary'].update(
            num_lesions=len(lesions),
            max_malignancy_probability=max((v['malignancy_probability'] for v in lesions), default=0.0),
            overall_label='no_lesion_detected'
            if not lesions
            else 'malignant_suspected'
            if any(v['label'] == 'malignant' for v in lesions)
            else 'benign',
            classifier_threshold=self.settings['classifier_threshold'],
        )
        result['image']['path'] = 'temporary-upload'
        source = dict(self.provenance)
        if details is not None:
            # Popped by the API before validation; sent beside the report, not inside it.
            source['explain'] = [details[i] for i in keep]
            if getattr(self, 'segmenter_version', None):
                # Popped by the API too: becomes the report's versioned segmentation block.
                polygons = [x['outline'] for x in source['explain'] if x.get('outline')]
                source['segmentation'] = (
                    {'status': 'available', 'polygons': polygons, 'model_version': self.segmenter_version}
                    if polygons
                    else {'status': 'unavailable', 'polygons': [], 'model_version': None}
                )
        return result, source
