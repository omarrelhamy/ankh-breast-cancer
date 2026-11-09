from types import SimpleNamespace

import cv2
import numpy as np
import torch
from torchvision import transforms

from pipeline import MammogramPipeline, annotate
from common import apply_clahe


def test_prediction_schema_and_consistent_threshold_labels(tmp_path):
    path = tmp_path / "image.png"
    gray = np.arange(128 * 128, dtype=np.uint8).reshape(128, 128)
    assert cv2.imwrite(str(path), gray)
    boxes = SimpleNamespace(xyxy=torch.tensor([[20, 20, 90, 90]]), conf=torch.tensor([0.2]))

    class Detector:
        def predict(self, image, **kwargs):
            np.testing.assert_array_equal(image[:, :, 0], apply_clahe(gray))
            return [SimpleNamespace(boxes=boxes)]

    pipe = MammogramPipeline.__new__(MammogramPipeline)
    pipe.device = torch.device("cpu")
    pipe.det_device = "cpu"
    pipe.detector = Detector()
    pipe.classifier = lambda image: torch.logit(torch.tensor(0.43998))
    pipe.tf = transforms.ToTensor()
    pipe.threshold = 0.44
    pipe.det_conf, pipe.imgsz, pipe.crop_pad, pipe.max_lesions = 0.1, 1024, 0.1, 10
    result, enhanced = pipe.predict(path)
    assert result["schema_version"] == "1.0"
    assert result["image"]["width"] == result["image"]["height"] == 128
    assert result["lesions"][0]["label"] == result["summary"]["overall_label"] == "benign"
    assert result["lesions"][0]["malignancy_probability"] == 0.44
    assert result["summary"]["num_lesions"] == 1
    assert annotate(enhanced, result).shape == (128, 128, 3)

    boxes.xyxy = torch.empty((0, 4))
    boxes.conf = torch.empty(0)
    result, _ = pipe.predict(path)
    assert result["lesions"] == []
    assert result["summary"]["overall_label"] == "no_lesion_detected"
