"""Exercise interrupted/resumed training with a tiny CPU network, not pretrained downloads."""

import sys
from pathlib import Path
import numpy as np
import pytest
import torch
from PIL import Image
from torch import nn
from torchvision import transforms
import train_classifier as training


class TinyClassifier(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(nn.Conv2d(3, 2, 1), nn.ReLU(), nn.AdaptiveAvgPool2d(1))
        self.classifier = nn.Linear(2, 1)

    def forward(self, x):
        return self.classifier(self.features(x).flatten(1))


@pytest.mark.parametrize("weight_decay", [1e-4, 1e-3])
def test_resume_matches_uninterrupted_and_never_reads_test(tmp_path, monkeypatch, weight_decay):
    torch.set_num_threads(1)
    monkeypatch.setattr(torch.cuda, 'is_available', lambda: False)
    monkeypatch.setattr(training, 'build_model', lambda pretrained: TinyClassifier())
    monkeypatch.setattr(training, 'train_transform', lambda: transforms.ToTensor())
    monkeypatch.setattr(training, 'eval_transform', lambda: transforms.ToTensor())
    data = tmp_path / 'data'
    # No test folder exists: an accidental test-set read fails this test.
    for split in ['train', 'val']:
        for label, value in [('benign', 30), ('malignant', 220)]:
            folder = data / split / label
            folder.mkdir(parents=True)
            for i in range(4):
                Image.fromarray(np.full((12, 12, 3), value + i, dtype=np.uint8)).save(folder / f'{i}.png')

    def run(out, resume=None, override_decay=None, data_identity=""):
        args = [
            'train_classifier.py',
            '--data',
            str(data),
            '--out',
            str(out),
            '--epochs',
            '2',
            '--batch',
            '2',
            '--workers',
            '0',
            '--freeze-epochs',
            '0',
            '--weight-decay',
            str(weight_decay if override_decay is None else override_decay),
            '--data-identity',
            data_identity,
        ]
        if resume:
            args += ['--resume', str(resume)]
        monkeypatch.setattr(sys, 'argv', args)
        training.main()

    baseline = tmp_path / 'baseline'
    resumed = tmp_path / 'resumed'
    run(baseline)
    save = training.save_atomic

    def interrupt_after_first_checkpoint(payload, path):
        save(payload, path)
        if Path(path).name == 'last.pt' and payload['epoch'] == 1:
            raise RuntimeError('simulated runtime interruption')

    monkeypatch.setattr(training, 'save_atomic', interrupt_after_first_checkpoint)
    with pytest.raises(RuntimeError, match='simulated runtime interruption'):
        run(resumed)
    monkeypatch.setattr(training, 'save_atomic', save)
    with pytest.raises(ValueError, match='weight_decay'):
        run(resumed, resumed / 'last.pt', override_decay=weight_decay * 10)
    with pytest.raises(ValueError, match='data_identity'):
        run(resumed, resumed / 'last.pt', data_identity='changed-inputs')
    run(resumed, resumed / 'last.pt')
    a = torch.load(baseline / 'last.pt', weights_only=False)
    b = torch.load(resumed / 'last.pt', weights_only=False)
    assert a['history'] == b['history']
    assert a['optimizer']['param_groups'][0]['weight_decay'] == weight_decay
    assert 'validation_loss' in a['history'][0]
    assert a['epoch'] == b['epoch'] == 2
    for key in a['model']:
        torch.testing.assert_close(a['model'][key], b['model'][key], rtol=0, atol=0)
    assert not (data / 'test').exists()
