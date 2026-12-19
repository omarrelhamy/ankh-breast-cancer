import argparse
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import torch

from vision import tiled_experiment as experiment
from vision.baseline import sha256
from vision.experiment_metrics import classification, localization, summarize
from vision.tiling import TiledDetector, merge_nms, tile_windows


def annotations():
    return pd.DataFrame([dict(patient_id='synthetic-patient', label='malignant', abnormality_type='calc',
                              x1=10, y1=10, x2=30, y2=30, W=100, H=100)])


def test_tile_coverage_and_budget():
    for w, h in [(1, 1), (1024, 1024), (2400, 3100)]:
        covered = np.zeros((h, w), dtype=bool)
        windows = tile_windows(w, h)
        assert len(windows) == len(set(windows))
        for x1, y1, x2, y2 in windows:
            covered[y1:y2, x1:x2] = True
        assert covered.all()
    for size, overlap in [(0, .25), (100, 1), (100, -.1)]:
        with pytest.raises(ValueError):
            tile_windows(100, 100, size, overlap)
    class NoCalls:
        def predict(self, *args, **kwargs):
            pytest.fail('Must reject pass budget before detector execution')
    with pytest.raises(ValueError, match='budget'):
        TiledDetector(NoCalls(), size=50, max_passes=1).predict(np.zeros((100, 100, 3)))


def test_coordinate_offsets_nms_and_small_image_single_pass():
    class Detector:
        calls = 0
        def predict(self, image, **kwargs):
            self.calls += 1
            return [SimpleNamespace(boxes=SimpleNamespace(xyxy=torch.tensor([[1., 2., 10., 12.]]),
                                                         conf=torch.tensor([.9])))]
    detector = Detector()
    boxes = TiledDetector(detector, size=50, overlap=0).predict(np.zeros((50, 100, 3)))[0].boxes
    assert detector.calls == 3  # global and two tiles
    np.testing.assert_allclose(boxes.xyxy, [[1, 2, 10, 12], [51, 2, 60, 12]])
    # Shared origin global and tile duplicate gets suppressed. Other tile is offset correctly.
    assert boxes.cls.tolist() == [0, 0]  # stub has no classes: zeros
    detector.calls = 0
    TiledDetector(detector).predict(np.zeros((20, 30, 3)))
    assert detector.calls == 1
    boxes, scores = merge_nms([[0, 0, 10, 10], [0, 0, 10, 10]], [.5, .9])
    assert len(boxes) == 1 and scores[0] == .9
    empty, scores = merge_nms([], [])
    assert empty.shape == (0, 4) and scores.size == 0


def test_one_to_one_matching_and_fixed_threshold_boundary():
    lesion = {'bbox_xyxy': [10, 10, 30, 30], 'detection_confidence': .5}
    result = localization([lesion, lesion], annotations())
    assert result['tp'] == 1 and result['unmatched'] == 1
    assert result['by_type']['calc'] == {'matched': 1, 'total': 1}
    report = classification([0, 1], [.3599, .36], .36)
    assert report['fp'] == report['fn'] == 0 and report['f1'] == 1
    assert classification([0, 0], [0., 0.], .36)['auc'] is None


def test_manifest_hash_leakage_and_validation_filter(tmp_path):
    frame = pd.concat([annotations().assign(split='val', image_uid='val-image'),
                       annotations().assign(split='test', image_uid='test-image', patient_id='test-patient')])
    path = tmp_path / 'manifest.csv'
    frame.to_csv(path, index=False)
    assert set(experiment.validation_manifest(path, sha256(path)).image_uid) == {'val-image'}
    with pytest.raises(ValueError, match='hash'):
        experiment.validation_manifest(path, 'wrong')
    frame.loc[frame.split.eq('test'), 'patient_id'] = 'synthetic-patient'
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match='leakage'):
        experiment.validation_manifest(path, sha256(path))


def test_resume_identity_and_output_protection(tmp_path):
    out = tmp_path / 'run'
    experiment.open_run(out, {'hash': 'one'}, False)
    experiment.open_run(out, {'hash': 'one'}, True)
    with pytest.raises(ValueError, match='exists'):
        experiment.open_run(out, {'hash': 'one'}, False)
    with pytest.raises(ValueError, match='identity'):
        experiment.open_run(out, {'hash': 'different'}, True)


def test_paired_execution_resume_and_full_report_without_real_models(tmp_path, monkeypatch):
    calls = []
    class FakePipeline:
        def __init__(self, *args, **kwargs):
            calls.append('load')
            self.device = torch.device('cpu')
            self.detector = object()
        def predict(self, path):
            calls.append(str(path))
            return {'lesions': [{'bbox_xyxy': [10, 10, 30, 30], 'detection_confidence': .2,
                                  'malignancy_probability': .8 if path.name == 'positive' else .1}]}, None
    images = [{'uid': 'positive', 'path': tmp_path / 'positive', 'annotations': annotations()},
              {'uid': 'negative', 'path': tmp_path / 'negative',
               'annotations': annotations().assign(patient_id='other', label='benign', abnormality_type='mass')}]
    args = argparse.Namespace(tile_size=1024, overlap=.25, max_passes=64, max_minutes=90, device='cpu',
                              stage='run', out=tmp_path / 'run', resume=False, artifact_root=tmp_path)
    monkeypatch.setattr(experiment, 'inputs', lambda a: (None, {'detector': 'synthetic', 'classifier': 'synthetic'}, images))
    monkeypatch.setattr(experiment, 'identity', lambda *a: {'stable': True})
    monkeypatch.setattr(experiment, 'verify_checkpoints', lambda *a: None)
    monkeypatch.setattr(experiment, 'MammogramPipeline', FakePipeline)
    monkeypatch.setattr(experiment, 'TiledDetector', lambda *a, **k: object())
    experiment.execute(args)
    result = json.loads((args.out / 'metrics.json').read_text())
    assert result['status'] == 'validation_complete'
    assert result['protocol'] == 'paired_raw_validation_v1'
    assert result['baseline']['f1'] == result['tiled']['f1'] == 1
    assert result['baseline']['threshold'] == result['tiled']['threshold'] == .36
    assert result['final_test_image_access'] is False and result['training'] is False
    original_calls = calls.copy()
    args.resume = True
    experiment.execute(args)
    assert calls == original_calls  # Resume never reruns a complete pair or loads models unnecessarily.
    assert result['decision'] == 'reject_or_inconclusive'  # No measured gain, no promotion.


def test_preflight_does_not_load_models(tmp_path, monkeypatch, capsys):
    args = argparse.Namespace(tile_size=1024, overlap=.25, max_passes=64, max_minutes=90, stage='preflight')
    monkeypatch.setattr(experiment, 'inputs', lambda a: (None, None, [{'passes': 4}]))
    monkeypatch.setattr(experiment, 'identity', lambda *a: {})
    monkeypatch.setattr(experiment, 'MammogramPipeline', lambda *a, **k: pytest.fail('No model loading in preflight'))
    experiment.execute(args)
    assert json.loads(capsys.readouterr().out)['models_loaded'] is False


def test_partial_report_never_accepts_candidate(tmp_path):
    out = tmp_path / 'run'
    (out / 'pairs').mkdir(parents=True)
    images = [{'uid': 'not-completed', 'annotations': annotations()}]
    experiment.report(out, images)
    assert json.loads((out / 'status.json').read_text())['status'] == 'partial'
    assert not (out / 'metrics.json').exists()


def test_replay_command_preserves_inputs_and_refuses_output_overwrite(tmp_path, monkeypatch):
    import sys
    from vision.experiment_metrics import replay_main
    source = tmp_path / 'saved.csv'
    source.write_text('truth,probability,lesion_type\n0,0.2,calc\n1,0.8,mass\n')
    digest = sha256(source)
    target = tmp_path / 'report.json'
    monkeypatch.setattr(sys, 'argv', ['replay', '--csv', str(source), '--out', str(target)])
    replay_main()
    result = json.loads(target.read_text())
    assert result['input_sha256'] == digest == sha256(source)
    assert result['groups']['all']['f1'] == 1
    with pytest.raises(FileExistsError):
        replay_main()
