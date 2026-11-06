"""Shared image utilities (OpenCV + NumPy only, no torch).

Both data preparation and inference use these functions, so the preprocessing
seen at training time is exactly what the model sees at inference time.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


def load_gray(path: str | Path) -> np.ndarray:
    """Read an image as an 8-bit single-channel array."""
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise FileNotFoundError(f"Could not read image: {path}")
    if img.dtype != np.uint8:
        img = cv2.normalize(img, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    return img


def apply_clahe(gray: np.ndarray, clip_limit: float = 2.0, tile_grid: int = 8) -> np.ndarray:
    """Contrast Limited Adaptive Histogram Equalization on a uint8 image."""
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile_grid, tile_grid))
    return clahe.apply(gray)


def to_3ch(gray: np.ndarray) -> np.ndarray:
    """Replicate a grayscale image into 3 channels (what YOLO expects)."""
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def mask_to_bbox(mask: np.ndarray, thresh: int = 127):
    """Tight (x1, y1, x2, y2) box around the non-zero pixels of a mask, or None."""
    ys, xs = np.where(mask > thresh)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def pad_box(box, img_w: int, img_h: int, pad: float = 0.10, min_size: int = 64):
    """Grow a box by `pad` (fraction of its size), enforce a minimum size,
    and clip to the image. Returns integer (x1, y1, x2, y2)."""
    x1, y1, x2, y2 = [float(v) for v in box]
    px, py = (x2 - x1) * pad, (y2 - y1) * pad
    x1, y1, x2, y2 = x1 - px, y1 - py, x2 + px, y2 + py
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    if x2 - x1 < min_size:
        x1, x2 = cx - min_size / 2, cx + min_size / 2
    if y2 - y1 < min_size:
        y1, y2 = cy - min_size / 2, cy + min_size / 2
    x1 = max(0, int(np.floor(x1)))
    y1 = max(0, int(np.floor(y1)))
    x2 = min(img_w, int(np.ceil(x2)))
    y2 = min(img_h, int(np.ceil(y2)))
    return x1, y1, x2, y2
