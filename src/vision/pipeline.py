"""End-to-end vision inference: mammogram -> lesion boxes -> malignancy probabilities.

Output is a schema_version 1.0 JSON document plus an annotated image. Genomic
interpretation and a dashboard consumer remain future work. Generic CLI defaults
are not the frozen M3 evaluation wrapper; see docs/M3_RESULTS_AND_EVIDENCE.md.

  python pipeline.py --image scan.jpg --detector runs/detector/yolov8s_baseline_v1/weights/best.pt \
                     --classifier runs/classifier/best.pt --out results/
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import torch
from PIL import Image

if __package__:
    from .cls_utils import CLASS_NAMES, build_model, eval_transform
else:
    from cls_utils import CLASS_NAMES, build_model, eval_transform
if __package__:
    from .common import apply_clahe, load_gray, pad_box, to_3ch
else:
    from common import apply_clahe, load_gray, pad_box, to_3ch


class MammogramPipeline:
    def __init__(self, detector_weights, classifier_ckpt, device=None,
                 det_conf=0.10, imgsz=1024, crop_pad=0.10, max_lesions=10):
        from ultralytics import YOLO  # imported lazily so common utilities work without it
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.det_device = (self.device.index or 0) if self.device.type == "cuda" else str(self.device)
        self.detector = YOLO(str(detector_weights))
        ckpt = torch.load(classifier_ckpt, map_location="cpu", weights_only=True)
        if ckpt.get("class_names", CLASS_NAMES) != CLASS_NAMES:
            raise ValueError("Checkpoint class order does not match the pipeline.")
        self.threshold = float(ckpt["threshold"])
        self.classifier = build_model(pretrained=False)
        self.classifier.load_state_dict(ckpt["model"])
        self.classifier.to(self.device).eval()
        self.tf = eval_transform(ckpt.get("img_size", 380))
        # low detection threshold on purpose: a missed lesion is never seen by the classifier
        self.det_conf, self.imgsz, self.crop_pad, self.max_lesions = det_conf, imgsz, crop_pad, max_lesions

    @torch.no_grad()
    def predict(self, image_path):
        gray = load_gray(image_path)
        H, W = gray.shape
        enh = apply_clahe(gray)  # same preprocessing as training
        res = self.detector.predict(to_3ch(enh), imgsz=self.imgsz, conf=self.det_conf,
                                    device=self.det_device, verbose=False)[0]
        boxes = res.boxes.xyxy.cpu().numpy()
        confs = res.boxes.conf.cpu().numpy()
        order = confs.argsort()[::-1][: self.max_lesions]

        lesions = []
        for rank, idx in enumerate(order, start=1):
            x1, y1, x2, y2 = pad_box(boxes[idx], W, H, pad=self.crop_pad)
            crop = Image.fromarray(enh[y1:y2, x1:x2]).convert("RGB")
            prob = torch.sigmoid(self.classifier(self.tf(crop).unsqueeze(0).to(self.device))).item()
            bx = [float(v) for v in boxes[idx]]
            lesions.append({
                "id": rank,
                "bbox_xyxy": [round(v, 1) for v in bx],
                "detection_confidence": round(float(confs[idx]), 4),
                "malignancy_probability": round(prob, 4),
                "label": CLASS_NAMES[int(prob >= self.threshold)],
            })

        max_p = max((l["malignancy_probability"] for l in lesions), default=0.0)
        if not lesions:
            overall = "no_lesion_detected"
        else:
            overall = "malignant_suspected" if any(l["label"] == "malignant" for l in lesions) else "benign"
        return {
            "schema_version": "1.0",
            "image": {"path": str(image_path), "width": W, "height": H},
            "lesions": lesions,
            "summary": {"num_lesions": len(lesions), "max_malignancy_probability": round(max_p, 4),
                        "overall_label": overall, "classifier_threshold": round(self.threshold, 3)},
        }, enh


def annotate(enh, result):
    img = to_3ch(enh)
    t = max(2, img.shape[1] // 400)
    for l in result["lesions"]:
        x1, y1, x2, y2 = [int(v) for v in l["bbox_xyxy"]]
        color = (0, 0, 255) if l["label"] == "malignant" else (0, 200, 0)
        cv2.rectangle(img, (x1, y1), (x2, y2), color, t)
        cv2.putText(img, f"{l['label']} {l['malignancy_probability']:.2f}", (x1, max(y1 - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX, t * 0.6, color, t)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", type=Path, required=True, help="image file or folder of images")
    ap.add_argument("--detector", type=Path, required=True)
    ap.add_argument("--classifier", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("results"))
    ap.add_argument("--det-conf", type=float, default=0.10)
    ap.add_argument("--imgsz", type=int, default=1024)
    if __package__:
        from .config import parse_args
    else:
        from config import parse_args
    a = parse_args(ap)

    a.out.mkdir(parents=True, exist_ok=True)
    pipe = MammogramPipeline(a.detector, a.classifier, det_conf=a.det_conf, imgsz=a.imgsz)
    paths = sorted(a.image.glob("*.jp*g")) + sorted(a.image.glob("*.png")) if a.image.is_dir() else [a.image]
    for p in paths:
        result, enh = pipe.predict(p)
        (a.out / f"{p.stem}.json").write_text(json.dumps(result, indent=2))
        if not cv2.imwrite(str(a.out / f"{p.stem}_annotated.jpg"), annotate(enh, result)):
            raise OSError(f"Could not write annotated image for {p.name}")
        s = result["summary"]
        print(f"{p.name}: {s['overall_label']} (max p={s['max_malignancy_probability']}, lesions={s['num_lesions']})")


if __name__ == "__main__":
    main()
