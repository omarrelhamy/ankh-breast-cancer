"""Phase 3 data: crops of detector boxes, labelled against the ground-truth lesions.

Runs a detector on every mammogram of the chosen splits and keeps the top boxes
(--conf, --max-boxes, same as the current rule). For each box:
  IoU < --normal-iou with every GT lesion  -> "normal" (detector hit on normal tissue)
  otherwise                                -> label of the best-overlapping lesion
Normal crops are capped at --cap x the number of GT lesion crops in that split.

Output (ImageFolder): OUT/<split>/{benign,malignant,normal}/
  GT lesion crops from the prepared data are linked in unchanged (names <uid>_<i>.jpg);
  detector crops are named det_<uid>_<rank>.jpg. mined.csv lists every detector crop.
Only the splits given with --splits are read; the test split is refused.

With --tile-detector the boxes come from the merged Phase 2c system instead: masses
(class 0) from --detector plus calcifications (class 1) from the tile detector run
tiled at native resolution, merged by NMS (IoU 0.5) and re-ranked by confidence.
"""
import argparse
import os
import shutil
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from .common import apply_clahe, load_gray, pad_box, to_3ch
from .prepare_data import list_images
from .tiling import iou

LABELS = ("benign", "malignant", "normal")


def label_boxes(boxes, lesions, normal_iou=0.1):
    """boxes: list of xyxy; lesions: DataFrame with x1..y2 and label. Returns one label per box."""
    gt = lesions[["x1", "y1", "x2", "y2"]].to_numpy(dtype=float)
    out = []
    for box in boxes:
        overlaps = iou(np.asarray(box, dtype=float), gt) if len(gt) else np.zeros(0)
        if not len(overlaps) or overlaps.max() < normal_iou:
            out.append("normal")
        else:
            out.append(lesions.label.iloc[int(overlaps.argmax())])
    return out


def merged_boxes(enh, model, imgsz, tiled, conf, device, merge_iou=0.5, mass=0, calc=1):
    """Masses from the whole-image detector + calcifications from the tiled detector."""
    from .tiling import merge_nms

    image = to_3ch(enh)
    parts = [(model.predict(image, imgsz=imgsz, conf=conf, device=device, verbose=False)[0], mass),
             (tiled.predict(image, imgsz=tiled.size, conf=conf, device=device, verbose=False)[0], calc)]
    xyxy, confs = [], []
    for res, keep_cls in parts:
        cls = res.boxes.cls.cpu().numpy().astype(int)
        xyxy.extend(res.boxes.xyxy.cpu().numpy()[cls == keep_cls])
        confs.extend(res.boxes.conf.cpu().numpy()[cls == keep_cls])
    boxes, scores = merge_nms(xyxy, confs, merge_iou)
    return boxes, scores


def cap_normals(mined, gt_counts, cap, seed):
    """Keep at most cap x GT crops of normal crops per split (random, reproducible)."""
    keep = []
    for split, rows in mined.groupby("split"):
        normal = rows[rows.label.eq("normal")]
        limit = int(cap * gt_counts.get(split, 0))
        if len(normal) > limit:
            normal = normal.sample(n=limit, random_state=seed)
        keep.append(pd.concat([rows[~rows.label.eq("normal")], normal]))
    return pd.concat(keep).sort_index() if keep else mined


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True, help="prepared data root (manifest.csv, classifier/)")
    ap.add_argument("--raw-root", type=Path, required=True, help="CBIS-DDSM folder with jpeg/")
    ap.add_argument("--detector", type=Path, required=True)
    ap.add_argument("--imgsz", type=int, required=True, help="the size the detector was trained at")
    ap.add_argument("--tile-detector", type=Path, help="Phase 2b tile detector: use the merged system")
    ap.add_argument("--tile-size", type=int, default=1024)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--splits", nargs="+", default=["train", "val"])
    ap.add_argument("--conf", type=float, default=0.10)
    ap.add_argument("--max-boxes", type=int, default=10)
    ap.add_argument("--normal-iou", type=float, default=0.1)
    ap.add_argument("--cap", type=float, default=2.0)
    ap.add_argument("--crop-pad", type=float, default=0.10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--device", default=None)
    a = ap.parse_args()
    if "test" in a.splits:
        ap.error("The test split is opened only in Phase 5")
    if a.out.exists():
        ap.error("Output exists; choose a fresh directory")

    import torch
    from ultralytics import YOLO

    manifest = pd.read_csv(a.data / "manifest.csv", dtype={"image_uid": str, "patient_id": str})
    manifest = manifest[manifest.split.isin(a.splits)]
    device = a.device or (0 if torch.cuda.is_available() else "cpu")
    model = YOLO(str(a.detector))
    tiled = None
    if a.tile_detector:
        from .tiling import TiledDetector
        tiled = TiledDetector(YOLO(str(a.tile_detector)), size=a.tile_size, max_passes=128)

    for split in a.splits:
        for label in LABELS:
            (a.out / split / label).mkdir(parents=True, exist_ok=True)
        for label in ("benign", "malignant"):
            for crop in (a.data / "classifier" / split / label).glob("*.jpg"):
                target = a.out / split / label / crop.name
                try:
                    os.symlink(crop.resolve(), target)
                except OSError:
                    shutil.copy2(crop, target)

    rows, crops = [], {}
    images = list(manifest.groupby("image_uid"))
    for n, (uid, lesions) in enumerate(images, start=1):
        files = list_images(a.raw_root / "jpeg" / uid)
        if not files:
            continue
        gray = load_gray(files[0])
        H, W = gray.shape
        enh = apply_clahe(gray)
        if tiled is None:
            res = model.predict(to_3ch(enh), imgsz=a.imgsz, conf=a.conf, device=device, verbose=False)[0]
            xyxy, confs = res.boxes.xyxy.cpu().numpy(), res.boxes.conf.cpu().numpy()
        else:
            xyxy, confs = merged_boxes(enh, model, a.imgsz, tiled, a.conf, device)
        order = confs.argsort()[::-1][: a.max_boxes]
        boxes = [xyxy[i] for i in order]
        for rank, (i, label) in enumerate(zip(order, label_boxes(boxes, lesions, a.normal_iou)), start=1):
            name = f"det_{uid}_{rank}.jpg"
            x1, y1, x2, y2 = pad_box(xyxy[i], W, H, pad=a.crop_pad)
            crops[(lesions.split.iloc[0], name)] = enh[y1:y2, x1:x2].copy()
            rows.append({"split": lesions.split.iloc[0], "image_uid": uid, "rank": rank, "name": name,
                         "label": label, "confidence": float(confs[i]),
                         "x1": float(xyxy[i][0]), "y1": float(xyxy[i][1]),
                         "x2": float(xyxy[i][2]), "y2": float(xyxy[i][3])})
        if n % 200 == 0:
            print(f"{n}/{len(images)} images")

    mined = pd.DataFrame(rows, columns=["split", "image_uid", "rank", "name", "label", "confidence",
                                        "x1", "y1", "x2", "y2"])
    gt_counts = manifest.groupby("split").size().to_dict()
    kept = cap_normals(mined, gt_counts, a.cap, a.seed)
    for r in kept.itertuples():
        cv2.imwrite(str(a.out / r.split / r.label / r.name), crops[(r.split, r.name)], [cv2.IMWRITE_JPEG_QUALITY, 95])
    kept.to_csv(a.out / "mined.csv", index=False)
    summary = kept.groupby(["split", "label"]).size().unstack(fill_value=0)
    print("GT lesion crops per split:", gt_counts)
    print("detector crops kept:\n", summary)
    print("normal crops before cap:", mined[mined.label.eq("normal")].groupby("split").size().to_dict())


if __name__ == "__main__":
    main()
