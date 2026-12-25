"""Packaging/configuration and validation-only regression checks; synthetic data only."""

import argparse
import importlib
import json
import sys
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest
import torch

from vision.config import parse_args


def parser():
    result = argparse.ArgumentParser()
    result.add_argument('--epochs', type=int, required=True)
    result.add_argument('--inspect', action='store_true')
    return result


def test_config_types_required_options_and_cli_precedence(tmp_path):
    config = tmp_path / 'run.toml'
    config.write_text('[options]\nepochs = 30\ninspect = true\n')
    args = parse_args(parser(), ['--config', str(config), '--epochs', '2'])
    assert args.epochs == 2 and args.inspect
    config.write_text('[options]\nepochs = "invalid"\n')
    with pytest.raises(SystemExit):
        parse_args(parser(), ['--config', str(config)])
    config.write_text('[options]\nepochs = 30\ntypo = 4\n')
    with pytest.raises(SystemExit):
        parse_args(parser(), ['--config', str(config)])


def test_all_modules_import_without_execution(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in (
        'baseline',
        'cls_utils',
        'common',
        'imaging_qa',
        'losses',
        'pipeline',
        'prepare_data',
        'train_classifier',
        'train_detector',
        'evaluate',
        'evaluate_validation_baseline',
    ):
        importlib.import_module('vision.' + name)
    assert list(tmp_path.iterdir()) == []


def test_evaluation_is_validation_only_and_preserves_checkpoint_threshold(tmp_path, monkeypatch):
    from vision import evaluate, pipeline
    from vision.train_classifier import metrics_at

    data = tmp_path / 'prepared'
    for label, color in [('benign', 0), ('malignant', 255)]:
        folder = data / 'classifier/val' / label
        folder.mkdir(parents=True)
        Image.new('RGB', (8, 8), color=(color, color, color)).save(folder / 'synthetic.png')
    for folder in ('images', 'labels'):
        (data / 'detector' / folder / 'val').mkdir(parents=True)
    detector, classifier = tmp_path / 'detector.pt', tmp_path / 'classifier.pt'
    detector.write_bytes(b'synthetic')
    classifier.write_bytes(b'synthetic')
    out = tmp_path / 'evaluation'

    def val(**kwargs):
        assert kwargs['split'] == 'val' and kwargs['conf'] == 0.001
        yaml = (out / 'validation.yaml').read_text()
        assert 'test:' not in yaml and 'images/val' in yaml
        return SimpleNamespace(box=SimpleNamespace(map50=0.2, mr=0.3))

    class Classifier(torch.nn.Module):
        def forward(self, x):
            return torch.logit(torch.tensor([0.2, 0.44]))

    def fake_pipeline(*args, **kwargs):
        from torchvision.transforms import ToTensor

        return SimpleNamespace(
            detector=SimpleNamespace(val=val),
            det_device='cpu',
            classifier=Classifier(),
            device=torch.device('cpu'),
            tf=ToTensor(),
            threshold=0.44,
        )

    monkeypatch.setattr(pipeline, 'MammogramPipeline', fake_pipeline)
    monkeypatch.setattr(
        sys,
        'argv',
        [
            'ankh-evaluate',
            '--data',
            str(data),
            '--detector',
            str(detector),
            '--classifier',
            str(classifier),
            '--out',
            str(out),
        ],
    )
    evaluate.main()
    result = json.loads((out / 'metrics.json').read_text())
    expected = metrics_at(np.array([0.2, 0.44], dtype=np.float32), np.array([0, 1]), 0.44)
    assert result['classifier'] == expected
    assert result['split'] == 'val' and result['final_test_access'] is False
    assert classifier.read_bytes() == b'synthetic'
    with pytest.raises(SystemExit):
        evaluate.main()  # Existing results must never be overwritten.
