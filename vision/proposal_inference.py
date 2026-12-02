"""Run the archived experimental proposal veto and rescue on a mammogram."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy.special import expit
from sklearn.preprocessing import normalize
import torch
from ultralytics import YOLO

from scripts.proposal_correction.aggregate_cached import aggregate, proposal_scores
from .cls_utils import eval_transform
from .common import apply_clahe, load_gray, pad_box, to_3ch
from .localized_b4 import load_b4


def crop(image, box, transform):
    h, w = image.shape
    x, y, r, b = pad_box(box, w, h, pad=.1)
    pixels = image[y:b, x:r]
    return transform(Image.fromarray(pixels).convert("RGB"))


def rank_low(image, candidates, ranker):
    h, w = image.shape
    boxes, features = [], []
    for box, confidence in candidates:
        if not 0 < confidence < .01 or np.any(box[2:] <= box[:2]):
            continue
        x, y, r, b = pad_box(box, w, h, pad=.1)
        pixels = cv2.resize(image[y:b, x:r], (32, 32), interpolation=cv2.INTER_AREA)
        bw, bh = box[2:] - box[:2]
        features.append([np.log(confidence), np.log(bw/w), np.log(bh/h),
                         (y+b)/(2*h), abs((x+r)/w-1), pixels.mean()/255,
                         pixels.std()/255, np.mean(pixels < 10)])
        boxes.append(box)
    if not boxes:
        return None, 0.
    scaled = (np.array(features) - ranker["mean"]) / ranker["scale"]
    quality = expit((scaled @ ranker["coef"].T + ranker["intercept"]).ravel())
    index = int(quality.argmax())
    return boxes[index], float(quality[index])


def predict_boxes(detector, pixels, confidence, limit, device):
    result = detector.predict(pixels, imgsz=1024, conf=confidence, iou=.7,
                              max_det=limit, device=device, verbose=False)[0].boxes
    return list(zip(result.xyxy.cpu().numpy(), result.conf.cpu().numpy()))


@torch.inference_mode()
def score_image(image, detector, b4, heads, device):
    transform = eval_transform()
    pixels = to_3ch(image)
    retained = predict_boxes(detector, pixels, .05, 10, device)
    baseline = presence = bounded = 0.
    if retained:
        boxes, confidence = map(np.asarray, zip(*retained))
        tensors = torch.stack([crop(image, box, transform) for box in boxes]).to(device)
        embeddings = b4.avgpool(b4.features(tensors)).flatten(1)
        malignancy = b4.classifier(embeddings).sigmoid().flatten().cpu().numpy()
        lesion = proposal_scores(heads, normalize(embeddings.cpu().numpy()), binary=True)
        adjusted = lesion * malignancy
        baseline, presence = float(max(malignancy)), float(max(adjusted))
        bounded = aggregate(boxes, confidence, lesion, adjusted)

    with np.load(heads / "low_ranker.npz", allow_pickle=False) as ranker:
        low_box, quality = rank_low(image, predict_boxes(detector, pixels, .0001, 300, device), ranker)
    rescue = 0.
    if low_box is not None:
        original = b4(crop(image, low_box, transform).unsqueeze(0).to(device)).sigmoid().item()
        rescue = original * quality
    return {"baseline_score": baseline, "presence_score": presence, "bounded_score": bounded,
            "rescue_score": rescue, "rescue_box": None if low_box is None else low_box.tolist()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("image", "yolo", "b4", "heads"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--veto-cutoff", type=float)
    parser.add_argument("--rescue-cutoff", type=float)
    args = parser.parse_args()
    if (args.veto_cutoff is None) != (args.rescue_cutoff is None):
        parser.error("Supply both cutoffs to emit an experimental binary call")
    image = apply_clahe(load_gray(args.image))
    result = score_image(image, YOLO(str(args.yolo)), load_b4(args.b4, args.device),
                         args.heads, args.device)
    if args.veto_cutoff is not None:
        result["experimental_call"] = ((result["baseline_score"] >= .36
                                        and result["presence_score"] >= args.veto_cutoff)
                                       or result["rescue_score"] > args.rescue_cutoff)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
