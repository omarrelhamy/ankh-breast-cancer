"""Calcification tiles keep native resolution, drop masses and never touch the test split."""
import json

import cv2
import numpy as np

from vision.make_calc_tiles import build, tile_labels


def test_tile_labels_clip_and_visibility():
    window = (0, 0, 100, 100)
    # Fully inside, half inside (kept at 0.5), mostly outside (dropped).
    boxes = [(10, 10, 20, 20), (90, 40, 110, 60), (95, 0, 140, 10)]
    lines = tile_labels(boxes, window, min_visible=0.5)
    assert len(lines) == 2
    cls, cx, cy, w, h = lines[1].split()
    assert cls == "0" and float(cx) == 0.95 and float(w) == 0.1
    # A cluster outline larger than the tile is kept, clipped to the whole tile.
    assert tile_labels([(-50, -50, 150, 150)], window) == ["0 0.500000 0.500000 1.000000 1.000000"]


def test_build_keeps_calcs_only_and_samples_negatives(tmp_path):
    src = tmp_path / "src"
    for split in ("train", "val", "test"):
        (src / "images" / split).mkdir(parents=True)
        (src / "labels" / split).mkdir(parents=True)
    image = np.full((200, 300), 120, np.uint8)
    image[:, 250:] = 0  # background column: negative tiles there are skipped
    for split in ("train", "val", "test"):
        cv2.imwrite(str(src / "images" / split / "a.jpg"), image)
        # class 1 calc in the top-left tile, class 0 mass in the bottom-right
        (src / "labels" / split / "a.txt").write_text(
            "1 0.1 0.1 0.04 0.04\n0 0.7 0.8 0.1 0.1\n")
    out = tmp_path / "tiles"
    stats = build(src, out, size=100, overlap=0.0, neg_ratio=1.0)
    assert not (out / "images" / "test").exists()
    for split in ("train", "val"):
        labels = sorted((out / "labels" / split).glob("*.txt"))
        texts = [p.read_text() for p in labels]
        assert stats[split]["positive_tiles"] == 1 and stats[split]["negative_tiles"] == 1
        assert sum(1 for t in texts if t.strip()) == 1
        assert all(line.startswith("0 ") for t in texts for line in t.split("\n") if line)
        tile = cv2.imread(str(out / "images" / split / "a_0_0.jpg"), cv2.IMREAD_GRAYSCALE)
        assert tile.shape == (100, 100)  # native resolution, no resize
    audit = json.loads((out / "tiles_audit.json").read_text())
    assert audit["settings"]["size"] == 100


def test_with_masses_keeps_two_classes(tmp_path):
    src = tmp_path / "src"
    for sub in ("images/train", "labels/train", "images/val", "labels/val"):
        (src / sub).mkdir(parents=True)
    image = np.full((200, 300), 120, np.uint8)
    for split in ("train", "val"):
        cv2.imwrite(str(src / "images" / split / "a.jpg"), image)
        (src / "labels" / split / "a.txt").write_text("1 0.1 0.1 0.04 0.04\n0 0.7 0.8 0.1 0.1\n")
    out = tmp_path / "tiles"
    stats = build(src, out, size=100, overlap=0.0, neg_ratio=0.0, with_masses=True)
    assert stats["train"]["positive_tiles"] == 2
    lines = [l for p in (out / "labels" / "train").glob("*.txt") for l in p.read_text().split("\n") if l]
    assert sorted(l[0] for l in lines) == ["0", "1"]
    assert "1: calcification" in (out / "dataset.yaml").read_text()
