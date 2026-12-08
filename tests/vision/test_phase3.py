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
