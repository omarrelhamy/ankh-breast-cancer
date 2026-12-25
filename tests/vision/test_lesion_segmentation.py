"""Lesion outline U-Net: shapes, box geometry, polygon mapping and a tiny CPU train/eval."""

import json
import random
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import torch

from vision.lesion_segmentation import SIZE, UNet, dice_iou, evaluate, jitter_box, mask_polygon, sample, to_mask, train


def test_unet_keeps_odd_sizes():
    x = torch.zeros(2, 1, 61, 83)
    assert UNet(width=4)(x).shape == x.shape


def test_dice_iou():
    a = np.zeros((4, 4), bool)
    a[:2] = True
    b = np.zeros((4, 4), bool)
    b[1:3] = True
    d, j = dice_iou(a, b)
    assert abs(d - 0.5) < 1e-9 and abs(j - 1 / 3) < 1e-9
    assert dice_iou(a, a) == (1.0, 1.0)


def test_jitter_is_seeded_and_bounded():
    box = (100, 100, 200, 300)
    one, two = jitter_box(box, random.Random(3)), jitter_box(box, random.Random(3))
    assert one == two and one != box
    assert abs((one[0] + one[2]) / 2 - 150) <= 15 + 1e-9


def test_largest_component_only():
    p = np.zeros((20, 20))
    p[2:5, 2:5] = 1
    p[10:18, 10:18] = 1
    m = to_mask(p)
    assert m.sum() == 64 and m[3, 3] == 0


def test_outline_maps_back_to_image_pixels():
    image = np.zeros((800, 600), np.uint8)
    cv2.circle(image, (300, 400), 50, 255, -1)
    box = (250.0, 350.0, 351.0, 451.0)
    x, y, (ox, oy, w, h) = sample(image, image, box)
    assert x.shape == (SIZE, SIZE)
    poly = mask_polygon((y > 127).astype(np.uint8), ox, oy, w / SIZE, h / SIZE, image.shape)
    assert all(type(v) is float for pt in poly for v in pt)  # JSON/validator-safe
    pts = np.array(poly, np.float32)
    assert 3 <= len(pts) <= 200
    assert abs(pts[:, 0].mean() - 300) < 4 and abs(pts[:, 1].mean() - 400) < 4
    assert abs(cv2.contourArea(pts) - np.pi * 50**2) / (np.pi * 50**2) < 0.1


def _fake_crops(root, n=6):
    (root / "crops").mkdir(parents=True)
    rows = []
    for i in range(n):
        img = np.full((120, 100), 40, np.uint8)
        msk = np.zeros_like(img)
        cv2.ellipse(msk, (50, 60), (20 + i, 25), 0, 0, 360, 255, -1)
        img[msk > 0] = 200
        cv2.imwrite(str(root / "crops" / f"c{i}.png"), img)
        cv2.imwrite(str(root / "crops" / f"c{i}_mask.png"), msk)
        rows.append(
            dict(
                name=f"c{i}",
                split=["train", "train", "val", "val", "test", "test"][i % 6],
                patient_id=f"P{i}",
                image_uid=f"u{i}",
                abnormality_type=["mass", "calc"][i % 2],
                label=i % 2,
                bx1=50 - 20 - i,
                by1=35,
                bx2=50 + 20 + i,
                by2=85,
                box_w=40,
                box_h=50,
            )
        )
    pd.DataFrame(rows).to_csv(root / "crops.csv", index=False)


def test_tiny_train_and_evaluate(tmp_path):
    _fake_crops(tmp_path)
    train(tmp_path, epochs=1, batch=2, width=4, workers=0, device="cpu")
    assert (tmp_path / "unet_best.pt").exists()
    res = evaluate(tmp_path, "val", device="cpu")
    saved = json.loads((tmp_path / "metrics_val.json").read_text())
    assert saved["lesions"] == 2 == res["lesions"]
    for mode in ("gt_box", "jittered_box"):
        assert {"all", "mass", "calc"} <= set(saved[mode])
        assert 0 <= saved[mode]["all"]["dice"] <= 1


def test_build_from_fake_cbis(tmp_path):
    from test_prepare_data import make_fake, run_prepare
    from vision.lesion_segmentation import build, crop_box

    root = tmp_path / "kaggle"
    make_fake(root)
    run_prepare(root, tmp_path / "data")
    manifest = tmp_path / "data" / "manifest.csv"
    df = build(root, manifest, tmp_path / "seg")
    split = pd.read_csv(manifest).drop_duplicates("patient_id").set_index("patient_id").split
    assert len(df) == 20 and (df.split == df.patient_id.map(split)).all()
    r = df.iloc[0]
    msk = cv2.imread(str(tmp_path / "seg" / "crops" / f"{r['name']}_mask.png"), cv2.IMREAD_GRAYSCALE)
    ys, xs = np.where(msk > 127)
    # the stored box is the mask's tight box in crop coordinates
    assert abs(xs.min() - r.bx1) <= 1 and abs(xs.max() + 1 - r.bx2) <= 1
    assert abs(ys.min() - r.by1) <= 1 and abs(ys.max() + 1 - r.by2) <= 1
    assert crop_box((10, 10, 20, 20), (0, 0, 100, 100), (50, 50)) == (5, 5, 10, 10)


def test_outline_path_imports_without_pandas():
    # The hosted demo bundle (deploy/vercel/pyproject.toml) has no pandas; only
    # build/train/evaluate may need it.
    import subprocess
    import sys

    code = "import sys; sys.modules['pandas'] = None\nfrom vision.lesion_segmentation import LesionSegmenter, UNet\n"
    src = str(Path(__file__).resolve().parents[2] / "src")
    r = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={**__import__("os").environ, "PYTHONPATH": src},
    )
    assert r.returncode == 0, r.stderr
