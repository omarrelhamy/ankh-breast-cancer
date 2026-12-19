"""Inference for the final imaging system frozen on 10 Dec 2026 (Phase 4, tested once in Phase 5).

Same steps as the Phase 5 evaluator (detector_eval --combine split=new:0+tiles:1 + max_prob rule):

  1. CLAHE-enhanced mammogram.
  2. Mass boxes (class 0) from the YOLOv8s 1536 px detector.
  3. Calcification boxes (class 1) from the YOLOv8s tile detector: one global pass plus
     1024 px tiles with 25% overlap, merged by NMS 0.7.
  4. Both box sets merged by NMS (IoU 0.5) and re-ranked by detector confidence.
  5. Boxes with confidence >= 0.10, top 10, each crop scored by the three-class
     EfficientNet-B4 (benign / malignant / normal); malignancy = softmax[malignant].
  6. Mammogram is malignant_suspected if any box reaches the frozen threshold (0.1976),
     which is the max_prob rule.

Output is the same schema_version 1.0 document as vision.pipeline, so the dashboard
reads it unchanged.

  python -m vision.system --image scan.jpg --mass-detector yolov8s_mass_1536.pt \
      --calc-detector yolov8s_calc_tiles_1024.pt --classifier b4_3class.pt \
      --threshold 0.1976 --out results/
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from .cls_utils import CLASS_NAMES, CLASS_NAMES_3, build_model, eval_transform
from .common import apply_clahe, load_gray, pad_box, to_3ch

MASS, CALC = 0, 1
FROZEN = {"conf": 0.10, "max_lesions": 10, "mass_imgsz": 1536, "tile_size": 1024,
          "combine_iou": 0.5, "crop_pad": 0.10, "proposal_conf": 0.001}


def merge_split(mass, calc, iou_threshold=0.5):
    """Masses from one detector + calcifications from the other, NMS, sorted by confidence.

    mass, calc: (xyxy array, conf array, cls array). Returns (xyxy, conf, cls) sorted.
    """
    from .tiling import merge_nms

    keep_m, keep_c = mass[2] == MASS, calc[2] == CALC
    xyxy = np.concatenate([mass[0][keep_m], calc[0][keep_c]]).reshape(-1, 4).astype(float)
    conf = np.concatenate([mass[1][keep_m], calc[1][keep_c]]).astype(float)
    cls = np.concatenate([mass[2][keep_m], calc[2][keep_c]]).astype(int)
    if not len(conf):
        return xyxy, conf, cls
    order = np.argsort(-conf, kind="stable")
    xyxy, conf, cls = xyxy[order], conf[order], cls[order]
    _, _, keep = merge_nms(xyxy, conf, iou_threshold, return_index=True)
    keep = np.asarray(keep, dtype=int)
    return xyxy[keep], conf[keep], cls[keep]


class MergedSystem:
    def __init__(self, mass_detector, calc_detector, classifier_ckpt, threshold, device=None, segmenter=None,
                 **settings):
        from ultralytics import YOLO
        from .tiling import TiledDetector

        self.settings = dict(FROZEN, **settings)
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.det_device = (self.device.index or 0) if self.device.type == "cuda" else "cpu"
        self.mass = YOLO(str(mass_detector))
        self.calc = TiledDetector(YOLO(str(calc_detector)), size=self.settings["tile_size"], max_passes=128)
        ckpt = torch.load(classifier_ckpt, map_location="cpu", weights_only=True)
        self.outputs = int(ckpt.get("outputs", 1))
        if ckpt.get("class_names", CLASS_NAMES) != (CLASS_NAMES_3 if self.outputs == 3 else CLASS_NAMES):
            raise ValueError("Checkpoint class order does not match the pipeline.")
        self.classifier = build_model(pretrained=False, outputs=self.outputs)
        self.classifier.load_state_dict(ckpt["model"])
        self.classifier.to(self.device).eval()
        self.tf = eval_transform(ckpt.get("img_size", 380))
        self.threshold = float(threshold)
        # Optional lesion outlines (vision.lesion_segmentation). Drawn inside the boxes only;
        # boxes, probabilities and the decision are the frozen system's, unchanged.
        self.segmenter = None
        if segmenter is not None:
            from .lesion_segmentation import LesionSegmenter
            self.segmenter = LesionSegmenter(segmenter, device=self.device)

    def _detect(self, model, image, imgsz):
        res = model.predict(image, imgsz=imgsz, conf=self.settings["proposal_conf"], device=self.det_device,
                            verbose=False, max_det=300)[0]
        return (res.boxes.xyxy.cpu().numpy().reshape(-1, 4), res.boxes.conf.cpu().numpy(),
                res.boxes.cls.cpu().numpy().astype(int))

    @torch.no_grad()
    def predict(self, image_path, details=None):
        """details: optional list; receives one entry per lesion (type, size, class split)
        for the dashboard's explanations. The schema 1.0 result is unchanged."""
        s = self.settings
        gray = load_gray(image_path)
        H, W = gray.shape
        enh = apply_clahe(gray)
        image = to_3ch(enh)
        xyxy, conf, cls = merge_split(self._detect(self.mass, image, s["mass_imgsz"]),
                                      self._detect(self.calc, image, s["tile_size"]), s["combine_iou"])
        lesions = []
        for j in range(min(len(conf), s["max_lesions"])):
            if conf[j] < s["conf"]:
                break  # sorted by confidence
            x1, y1, x2, y2 = pad_box(xyxy[j], W, H, pad=s["crop_pad"])
            crop = Image.fromarray(enh[y1:y2, x1:x2]).convert("RGB")
            logits = self.classifier(self.tf(crop).unsqueeze(0).to(self.device))
            soft = (None if self.outputs == 1 else torch.softmax(logits, dim=1)[0].tolist())
            prob = torch.sigmoid(logits).item() if soft is None else soft[1]
            lesions.append({
                "id": len(lesions) + 1,
                "bbox_xyxy": [round(float(v), 1) for v in xyxy[j]],
                "detection_confidence": round(float(conf[j]), 4),
                "malignancy_probability": round(prob, 4),
                "label": "malignant" if prob >= self.threshold else "benign",
            })
            if details is not None:
                bx1, by1, bx2, by2 = (float(v) for v in xyxy[j])
                details.append({
                    "type": "mass" if cls[j] == MASS else "calcification",
                    "size_px": [round(bx2 - bx1), round(by2 - by1)],
                    "probabilities": None if soft is None else
                        {name: round(float(p), 4) for name, p in zip(CLASS_NAMES_3, soft)},
                })
                # Masses only: on calcification boxes the U-Net was no better than an ellipse
                # filling the box (Phase 6, runs.csv phase6_unet_outlines).
                if self.segmenter is not None and cls[j] == MASS:
                    outline = self.segmenter.outline(enh, xyxy[j])
                    if outline:
                        details[-1]["outline"] = outline
        max_p = max((v["malignancy_probability"] for v in lesions), default=0.0)
        overall = ("no_lesion_detected" if not lesions else
                   "malignant_suspected" if any(v["label"] == "malignant" for v in lesions) else "benign")
        return {
            "schema_version": "1.0",
            "image": {"path": str(image_path), "width": W, "height": H},
            "lesions": lesions,
            "summary": {"num_lesions": len(lesions), "max_malignancy_probability": round(max_p, 4),
                        "overall_label": overall, "classifier_threshold": round(self.threshold, 4)},
        }, enh


def main():
    import cv2
    from .pipeline import annotate

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", type=Path, required=True, help="image file or folder of images")
    ap.add_argument("--mass-detector", type=Path, required=True)
    ap.add_argument("--calc-detector", type=Path, required=True)
    ap.add_argument("--classifier", type=Path, required=True)
    ap.add_argument("--threshold", type=float, required=True, help="frozen Phase 4 threshold")
    ap.add_argument("--out", type=Path, default=Path("results"))
    ap.add_argument("--segmenter", type=Path, default=None, help="optional U-Net outline checkpoint")
    ap.add_argument("--device", default=None)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    system = MergedSystem(a.mass_detector, a.calc_detector, a.classifier, a.threshold, device=a.device,
                          segmenter=a.segmenter)
    paths = sorted(a.image.glob("*.jp*g")) + sorted(a.image.glob("*.png")) if a.image.is_dir() else [a.image]
    for p in paths:
        result, enh = system.predict(p)
        (a.out / f"{p.stem}.json").write_text(json.dumps(result, indent=2))
        if not cv2.imwrite(str(a.out / f"{p.stem}_annotated.jpg"), annotate(enh, result)):
            raise OSError(f"Could not write annotated image for {p.name}")
        s = result["summary"]
        print(f"{p.name}: {s['overall_label']} (max p={s['max_malignancy_probability']}, lesions={s['num_lesions']})")


if __name__ == "__main__":
    main()
