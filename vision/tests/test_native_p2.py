import numpy as np
import torch
from ultralytics.nn.tasks import DetectionModel, yaml_model_load

from vision.native_p2 import SIZE, patch_labels, seed_p2, windows


def test_patch_label_projection_and_truncation():
    patch = np.array([100, 200, 100 + SIZE, 200 + SIZE])
    inside = np.array([120, 240, 220, 440])
    outside = np.array([5, 15, 50, 60])
    np.testing.assert_array_equal(
        patch_labels(patch, np.stack([inside, outside])),
        np.array([[70, 140, 100, 200]]) / SIZE,
    )
    assert patch_labels(patch, np.array([[99, 210, 160, 220]])) is None
    assert patch_labels(patch, outside.reshape(1, 4)).shape == (0, 4)
    assert windows((SIZE + 22, SIZE + 33)) == [(0, 0), (33, 0), (0, 22), (33, 22)]


def test_p2_keeps_original_prediction_heads_exact():
    original = DetectionModel(yaml_model_load('yolov8s.yaml'), nc=1, verbose=False).eval()
    extended = seed_p2(original).eval()
    assert extended.stride.tolist() == [4, 8, 16, 32]
    x = torch.zeros(1, 3, 64, 64)
    with torch.inference_mode():
        _, a = original(x)
        _, b = extended(x)
    for key in ('boxes', 'scores'):
        torch.testing.assert_close(b[key][..., -a[key].shape[-1]:], a[key], atol=0, rtol=0)
