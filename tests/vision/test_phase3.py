import pandas as pd
import torch

from vision.mine_normal import label_boxes, cap_normals
from vision.losses import FocalLoss
from vision.cls_utils import build_model, malignant_probability


def test_label_boxes_uses_iou_cutoff():
    lesions = pd.DataFrame({"x1": [10, 100], "y1": [10, 100], "x2": [50, 140], "y2": [50, 140],
                            "label": ["malignant", "benign"]})
    boxes = [[12, 12, 48, 48], [300, 300, 340, 340], [40, 40, 80, 80], [105, 105, 140, 140]]
    # third box overlaps the first lesion with IoU 0.03 < 0.1, so it is normal tissue
    assert label_boxes(boxes, lesions, normal_iou=0.1) == ["malignant", "normal", "normal", "benign"]
    assert label_boxes(boxes[:1], lesions.iloc[0:0], 0.1) == ["normal"]


def test_cap_normals_is_per_split_and_reproducible():
    mined = pd.DataFrame({"split": ["train"] * 10 + ["val"] * 3,
                          "label": ["normal"] * 9 + ["benign"] + ["normal"] * 3})
    kept = cap_normals(mined, {"train": 2, "val": 5}, cap=2.0, seed=1)
    assert (kept[kept.split.eq("train")].label.eq("normal").sum(), kept[kept.split.eq("val")].shape[0]) == (4, 3)
    assert kept.label.eq("benign").sum() == 1
    assert cap_normals(mined, {"train": 2, "val": 5}, 2.0, 1).index.tolist() == kept.index.tolist()


def test_focal_loss_and_three_class_head():
    loss = FocalLoss(gamma=2.0)
    logits = torch.tensor([[5.0, 0.0, 0.0], [0.0, 0.0, 5.0]])
    assert loss(logits, torch.tensor([0, 2])) < loss(logits, torch.tensor([1, 1]))
    model = build_model(pretrained=False, outputs=3).eval()
    with torch.no_grad():
        p = malignant_probability(model, torch.zeros(2, 3, 64, 64), outputs=3)
    assert p.shape == (2,) and bool(((p >= 0) & (p <= 1)).all())


def test_merged_boxes_takes_masses_from_whole_image_and_calcs_from_tiles():
    import numpy as np
    from types import SimpleNamespace
    from vision.mine_normal import merged_boxes

    def result(boxes, conf, cls):
        return [SimpleNamespace(boxes=SimpleNamespace(xyxy=torch.tensor(boxes, dtype=torch.float32),
                                                      conf=torch.tensor(conf), cls=torch.tensor(cls)))]
    whole = SimpleNamespace(predict=lambda *a, **k: result([[0, 0, 10, 10], [50, 50, 60, 60]], [0.8, 0.9], [0., 1.]))
    tiles = SimpleNamespace(size=1024, predict=lambda *a, **k: result([[0, 0, 10, 10], [70, 70, 80, 80]], [0.95, 0.4], [0., 1.]))
    boxes, scores = merged_boxes(np.zeros((100, 100), np.uint8), whole, 1536, tiles, 0.1, "cpu")
    np.testing.assert_allclose(scores, [0.8, 0.4])  # whole-image calc and tile mass dropped
    np.testing.assert_allclose(boxes, [[0, 0, 10, 10], [70, 70, 80, 80]])
