"""Bounded, deterministic full-image + tiled proposals for an existing detector.

Input is the pipeline's full-image CLAHE output; never enhance individual tiles again.
No weights, training behavior or existing pipeline defaults are modified.
"""
from types import SimpleNamespace

import numpy as np


def tile_windows(width, height, size=1024, overlap=0.25):
    if min(width, height, size) <= 0 or not 0 <= overlap < 1:
        raise ValueError('Positive dimensions and 0 <= overlap < 1 required')
    stride = max(1, int(size * (1 - overlap)))

    def starts(length):
        end = max(0, length - size)
        return sorted(set([*range(0, end + 1, stride), end]))

    return [(x, y, min(x + size, width), min(y + size, height))
            for y in starts(height) for x in starts(width)]


def iou(box, boxes):
    boxes = np.asarray(boxes, dtype=float).reshape(-1, 4)
    area = np.prod(np.maximum(0, np.minimum(box[2:], boxes[:, 2:]) -
                              np.maximum(box[:2], boxes[:, :2])), axis=1)
    union = np.prod(np.maximum(0, np.asarray(box[2:]) - box[:2])) + \
        np.prod(np.maximum(0, boxes[:, 2:] - boxes[:, :2]), axis=1) - area
    return np.divide(area, union, out=np.zeros_like(area), where=union > 0)


def merge_nms(boxes, scores, threshold=0.7, limit=300, return_index=False):
    """Stable greedy NMS; original/global proposals win exact confidence ties.

    With return_index=True the kept positions are returned too (to carry classes)."""
    boxes = np.asarray(boxes, dtype=float).reshape(-1, 4)
    scores = np.asarray(scores, dtype=float)
    if len(boxes) != len(scores) or not np.isfinite(boxes).all() or not np.isfinite(scores).all():
        raise ValueError('Invalid detection arrays')
    order = np.argsort(-scores, kind='stable')
    keep = []
    while len(order) and len(keep) < limit:
        index = order[0]
        keep.append(index)
        order = order[1:][iou(boxes[index], boxes[order[1:]]) <= threshold]
    if return_index:
        return boxes[keep], scores[keep], np.asarray(keep, dtype=int)
    return boxes[keep], scores[keep]


class TiledDetector:
    """Adapter implementing the predict interface already used by MammogramPipeline."""
    def __init__(self, detector, size=1024, overlap=0.25, merge_iou=0.7, max_passes=64):
        self.detector = detector
        self.size, self.overlap, self.merge_iou = size, overlap, merge_iou
        self.max_passes = max_passes

    def predict(self, image, **kwargs):
        import torch  # only inference needs torch; tile_windows is also used to build training tiles

        h, w = image.shape[:2]
        windows = tile_windows(w, h, self.size, self.overlap)
        # A small image needs one global pass, not an identical second pass.
        windows = [window for window in windows if window != (0, 0, w, h)]
        if len(windows) + 1 > self.max_passes:
            raise ValueError('Tile pass budget exceeded; no image was processed')
        boxes, scores, classes = [], [], []
        for x1, y1, x2, y2 in [(0, 0, w, h), *windows]:
            result = self.detector.predict(np.ascontiguousarray(image[y1:y2, x1:x2]), **kwargs)[0]
            mapped = result.boxes.xyxy.cpu().numpy().astype(float, copy=True)
            mapped += np.array([x1, y1, x1, y1])
            mapped[:, [0, 2]] = mapped[:, [0, 2]].clip(0, w)
            mapped[:, [1, 3]] = mapped[:, [1, 3]].clip(0, h)
            boxes.extend(mapped)
            conf = result.boxes.conf.cpu().numpy()
            scores.extend(conf)
            cls = getattr(result.boxes, 'cls', None)
            classes.extend(cls.cpu().numpy() if cls is not None else np.zeros(len(conf)))
        boxes, scores, keep = merge_nms(boxes, scores, self.merge_iou, return_index=True)
        classes = np.asarray(classes, dtype=float).reshape(-1)[keep]
        return [SimpleNamespace(boxes=SimpleNamespace(xyxy=torch.tensor(boxes), conf=torch.tensor(scores),
                                                      cls=torch.tensor(classes)))]
