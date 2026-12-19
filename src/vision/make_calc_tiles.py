"""Phase 2b: full-resolution tiles for a calcification detector (optionally masses too).

Reads the Phase 1 two-class YOLO data (images at full resolution, class 1 =
calcification) and writes a one-class YOLO dataset of square tiles cut at native
resolution, so specks a few pixels wide are not shrunk away.

- Tiles come from vision.tiling.tile_windows (the same windows used at inference).
- A calcification box is kept in a tile if at least --min-visible of its area is
  inside, or if its clipped part fills a quarter of the tile (cluster outlines can be
  larger than a tile); it is clipped to the tile.
- Every tile with a calcification is kept. Tiles without one are kept only if they
  contain breast tissue (mean grey >= --min-tissue) and are sampled at
  --neg-ratio negatives per positive tile, per split, with a fixed seed.
- By default only calcifications are kept (one class). With --with-masses, masses are
  kept as well (0 = mass, 1 = calcification), so the tile detector can be compared with
  the 1536 px whole-image detector on masses too.

Only train and val are tiled; the test split is never read.

Usage:
  python -m vision.make_calc_tiles --src PHASE1/data/detector --out TILES [--size 1024]
"""
import argparse
import json
import random
from pathlib import Path

import cv2
import numpy as np

from .tiling import tile_windows

MASS, CALC = 0, 1


def read_boxes(label_path, width, height, cls=CALC):
    """YOLO normalised labels -> pixel xyxy boxes of one class."""
    boxes = []
    if label_path.exists():
        for line in label_path.read_text().split("\n"):
            parts = line.split()
            if len(parts) != 5 or int(parts[0]) != cls:
                continue
            cx, cy, w, h = map(float, parts[1:])
            boxes.append(((cx - w / 2) * width, (cy - h / 2) * height,
                          (cx + w / 2) * width, (cy + h / 2) * height))
    return boxes


def tile_labels(boxes, window, min_visible=0.5, cls=0):
    """Boxes clipped to the window, as YOLO lines relative to the tile."""
    x1, y1, x2, y2 = window
    tw, th = x2 - x1, y2 - y1
    lines = []
    for bx1, by1, bx2, by2 in boxes:
        area = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
        cx1, cy1, cx2, cy2 = max(bx1, x1), max(by1, y1), min(bx2, x2), min(by2, y2)
        inside = max(0.0, cx2 - cx1) * max(0.0, cy2 - cy1)
        # Large cluster outlines can be bigger than a tile: keep the clipped part when
        # it fills at least a quarter of the tile, even if under min_visible of the box.
        if area <= 0 or (inside / area < min_visible and inside < 0.25 * tw * th):
            continue
        lines.append(f"{cls} {((cx1 + cx2) / 2 - x1) / tw:.6f} {((cy1 + cy2) / 2 - y1) / th:.6f} "
                     f"{(cx2 - cx1) / tw:.6f} {(cy2 - cy1) / th:.6f}")
    return lines


def build(src, out, size=1024, overlap=0.25, min_visible=0.5, neg_ratio=1.0,
          min_tissue=20, seed=42, splits=("train", "val"), with_masses=False):
    src, out = Path(src), Path(out)
    rng = random.Random(seed)
    stats = {}
    for split in splits:
        assert split != "test", "the test split is never tiled"
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)
        positives, negatives = 0, []
        for image_path in sorted((src / "images" / split).glob("*.jpg")):
            image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
            if image is None:
                raise ValueError(f"Unreadable image {image_path}")
            h, w = image.shape
            label_path = src / "labels" / split / f"{image_path.stem}.txt"
            calcs = read_boxes(label_path, w, h, CALC)
            masses = read_boxes(label_path, w, h, MASS) if with_masses else []
            for window in tile_windows(w, h, size, overlap):
                x1, y1, x2, y2 = window
                name = f"{image_path.stem}_{x1}_{y1}"
                lines = (tile_labels(masses, window, min_visible, cls=MASS) +
                         tile_labels(calcs, window, min_visible, cls=CALC if with_masses else 0))
                if lines:
                    cv2.imwrite(str(out / "images" / split / f"{name}.jpg"), image[y1:y2, x1:x2],
                                [cv2.IMWRITE_JPEG_QUALITY, 95])
                    (out / "labels" / split / f"{name}.txt").write_text("\n".join(lines) + "\n")
                    positives += 1
                elif float(image[y1:y2, x1:x2].mean()) >= min_tissue:
                    negatives.append((image_path, window, name))
        keep = rng.sample(negatives, min(len(negatives), int(round(positives * neg_ratio))))
        for image_path, (x1, y1, x2, y2), name in keep:
            image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
            cv2.imwrite(str(out / "images" / split / f"{name}.jpg"), image[y1:y2, x1:x2],
                        [cv2.IMWRITE_JPEG_QUALITY, 95])
            (out / "labels" / split / f"{name}.txt").write_text("")
        stats[split] = {"positive_tiles": positives, "negative_tiles": len(keep),
                        "negative_candidates": len(negatives)}
    names = "  0: mass\n  1: calcification\n" if with_masses else "  0: calcification\n"
    (out / "dataset.yaml").write_text(
        f"path: {out.resolve()}\ntrain: images/train\nval: images/val\nnames:\n{names}")
    settings = dict(size=size, overlap=overlap, min_visible=min_visible, neg_ratio=neg_ratio,
                    min_tissue=min_tissue, seed=seed, with_masses=with_masses)
    (out / "tiles_audit.json").write_text(json.dumps({"settings": settings, "stats": stats}, indent=2))
    return stats


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", type=Path, required=True, help="Phase 1 data/detector folder")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--size", type=int, default=1024)
    ap.add_argument("--overlap", type=float, default=0.25)
    ap.add_argument("--min-visible", type=float, default=0.5)
    ap.add_argument("--neg-ratio", type=float, default=1.0)
    ap.add_argument("--min-tissue", type=float, default=20)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--with-masses", action="store_true", help="also keep masses (2 classes)")
    a = ap.parse_args()
    stats = build(a.src, a.out, a.size, a.overlap, a.min_visible, a.neg_ratio, a.min_tissue, a.seed,
                  with_masses=a.with_masses)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
