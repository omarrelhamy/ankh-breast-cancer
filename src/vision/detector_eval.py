"""Phase 2 evaluation: compare detectors on the 348 validation mammograms.

Every detector is paired with the same current classifier and the same current
decision rule, so the only thing that changes is the detector:

  boxes with detector confidence >= --conf, top --max-boxes by confidence,
  each crop scored by the EfficientNet-B4 classifier,
  mammogram score = highest malignant probability (0 if no box),
  malignant if score >= --system-threshold (0.36, chosen on validation in Nov 2026).

Validation images that are byte-identical (same patient, same pixels) are merged into
one mammogram, as in the authorised cohort amendment: 355 UIDs -> 348 mammograms,
405 lesions, image truth = any malignant lesion. Only validation rows are read.

Writes metrics.json (per detector: per-class recall, unmatched boxes per image,
detector F1, whole-system F1/recall/AUC) and boxes.csv (every kept box, for Phase 4).

A detector given as NAME=PATH@tile1024 runs tiled at native resolution (one global
pass plus 1024 px tiles with 25% overlap, merged by NMS), as the tile detector was
trained. --combine builds a merged system from detectors already run, optionally
keeping only some classes from each (0 = mass, 1 = calcification):

  --combine split=new:0+tiles:1     masses from new, calcifications from tiles
  --combine union=new+tiles         every box from both

Merged boxes go through NMS (--combine-iou) and are re-ranked by confidence, then the
same rule applies. Boxes up to rank --classify-boxes are scored by the classifier so
merged top-10 boxes have probabilities; metrics report any kept box left unscored.

Usage:
  python -m vision.detector_eval --raw-root CBIS --manifest DATA/manifest.csv \
      --classifier b4.pt --detector old=yolo_old.pt@1024 --detector new=best.pt@1536 --out OUT
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .common import apply_clahe, load_gray, pad_box, to_3ch
from .experiment_metrics import classification, localization
from .prepare_data import list_images

EXPECTED = {"lesions": 405, "uids": 355, "mammograms": 348}


def file_sha256(path):
    with Path(path).open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def validation_cohort(manifest_path, raw_root, split="val"):
    """Validation lesions with byte-identical images merged to one canonical UID."""
    rows = pd.read_csv(manifest_path, dtype={"image_uid": str, "patient_id": str})
    val = rows[rows.split.eq(split)].reset_index(drop=True)
    if val.empty:
        raise ValueError(f"No {split} rows in the manifest")
    paths, digests = {}, {}
    for uid in sorted(val.image_uid.unique()):
        files = list_images(Path(raw_root) / "jpeg" / uid)
        if not files:
            raise FileNotFoundError(f"Missing validation image {uid}")
        paths[uid], digests[uid] = files[0], file_sha256(files[0])
    groups = {}
    for uid, digest in digests.items():
        groups.setdefault(digest, []).append(uid)
    canonical = {}
    for uids in groups.values():
        group = val[val.image_uid.isin(uids)]
        if group.patient_id.nunique() != 1:
            raise ValueError("Identical images belong to different patients")
        canonical.update({uid: min(uids) for uid in uids})
    val["mammogram"] = val.image_uid.map(canonical)
    counts = {"lesions": len(val), "uids": val.image_uid.nunique(), "mammograms": val.mammogram.nunique()}
    return val, {m: paths[m] for m in val.mammogram.unique()}, counts


def parse_detector(spec):
    """NAME=PATH@IMGSZ (whole image) or NAME=PATH@tileSIZE (tiled at native resolution)."""
    name, rest = spec.split("=", 1)
    path, _, size = rest.rpartition("@")
    tiled = size.startswith("tile")
    size = size[4:] if tiled else size
    if not path or not size.isdigit():
        raise argparse.ArgumentTypeError("Use NAME=PATH@IMGSZ or NAME=PATH@tile1024")
    return name, Path(path), int(size), tiled


def parse_combine(spec):
    """NAME=DET[:CLS[,CLS]]+DET[:CLS] -> (name, [(det, classes or None), ...])."""
    name, _, rest = spec.partition("=")
    parts = []
    for part in rest.split("+"):
        det, _, cls = part.partition(":")
        if not det:
            raise argparse.ArgumentTypeError("Use NAME=DET[:CLS]+DET[:CLS], e.g. split=new:0+tiles:1")
        parts.append((det, {int(c) for c in cls.split(",")} if cls else None))
    if not name or len(parts) < 2:
        raise argparse.ArgumentTypeError("A combination needs a name and at least two parts")
    return name, parts


def combine_boxes(boxes, name, parts, iou_threshold=0.5):
    """Merge saved boxes of several detectors into one detector NAME (NMS, re-ranked)."""
    from .tiling import merge_nms

    pieces = []
    for det, classes in parts:
        mine = boxes[boxes.detector == det]
        if mine.empty:
            raise ValueError(f"Combination {name}: detector {det} has no boxes")
        if classes is not None:
            mine = mine[mine.box_class.isin(classes)]
        pieces.append(mine)
    pool = pd.concat(pieces, ignore_index=True)
    out = []
    for mammogram, group in pool.groupby("mammogram", sort=True):
        group = group.sort_values("confidence", ascending=False, kind="stable").reset_index(drop=True)
        _, _, keep = merge_nms(group[["x1", "y1", "x2", "y2"]].to_numpy(float),
                               group.confidence.to_numpy(float), iou_threshold, return_index=True)
        kept = group.iloc[keep].copy()
        kept["rank"] = np.arange(1, len(kept) + 1)
        out.append(kept)
    merged = pd.concat(out, ignore_index=True) if out else pool.iloc[:0].copy()
    merged["detector"] = name
    return merged


def detector_f1(loc):
    tp, fp, fn = loc["tp"], loc["unmatched"], loc["total"] - loc["tp"]
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0


def summarize(val, boxes, names, conf, max_boxes, threshold):
    result = {}
    lesions_by_image = {m: g for m, g in val.groupby("mammogram")}
    truth = val.groupby("mammogram").label.apply(lambda x: int(x.eq("malignant").any()))
    for name in names:
        kept = boxes[(boxes.detector == name) & (boxes.confidence >= conf) & (boxes["rank"] <= max_boxes)]
        tp = unmatched = total = unscored = 0
        by_type = {"mass": [0, 0], "calc": [0, 0]}
        scores = []
        for mammogram, annotations in lesions_by_image.items():
            mine = kept[kept.mammogram == mammogram]
            loc = localization([{"bbox_xyxy": [r.x1, r.y1, r.x2, r.y2], "detection_confidence": r.confidence}
                                for r in mine.itertuples()], annotations.reset_index(drop=True))
            tp, unmatched, total = tp + loc["tp"], unmatched + loc["unmatched"], total + loc["total"]
            for kind in by_type:
                by_type[kind][0] += loc["by_type"][kind]["matched"]
                by_type[kind][1] += loc["by_type"][kind]["total"]
            unscored += int(mine.malignant_probability.isna().sum())
            scores.append(float(mine.malignant_probability.max()) if mine.malignant_probability.notna().any() else 0.0)
        y = truth.loc[list(lesions_by_image)].to_numpy()
        system = classification(y, np.array(scores), threshold)
        loc_all = {"tp": tp, "unmatched": unmatched, "total": total}
        result[name] = {
            "whole_system": {k: system[k] for k in ("n", "threshold", "f1", "sensitivity", "specificity",
                                                    "precision", "auc", "tp", "fp", "fn", "tn")},
            "detector": {"recall": tp / total, "detector_f1": detector_f1(loc_all),
                         "unmatched_per_image": unmatched / len(lesions_by_image),
                         "mass_recall": by_type["mass"][0] / by_type["mass"][1],
                         "calc_recall": by_type["calc"][0] / by_type["calc"][1],
                         "mass": by_type["mass"], "calc": by_type["calc"],
                         "kept_boxes_unscored": unscored},
        }
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-root", type=Path, required=True, help="CBIS-DDSM folder with jpeg/")
    ap.add_argument("--manifest", type=Path, required=True, help="prepared manifest.csv (validation rows are used)")
    ap.add_argument("--classifier", type=Path, required=True)
    ap.add_argument("--detector", type=parse_detector, action="append", required=True,
                    help="NAME=PATH@IMGSZ or NAME=PATH@tile1024")
    ap.add_argument("--combine", type=parse_combine, action="append", default=[],
                    help="NAME=DET[:CLS]+DET[:CLS], e.g. split=new:0+tiles:1")
    ap.add_argument("--combine-iou", type=float, default=0.5)
    ap.add_argument("--classify-boxes", type=int, default=20,
                    help="score boxes up to this rank (>= --max-boxes) so merged systems are scored")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--conf", type=float, default=0.10)
    ap.add_argument("--max-boxes", type=int, default=10)
    ap.add_argument("--system-threshold", type=float, default=0.36)
    ap.add_argument("--save-conf", type=float, default=0.001, help="boxes saved for Phase 4")
    ap.add_argument("--device", default=None)
    ap.add_argument("--split", default="val", choices=["val", "test"],
                    help="test only for the single Phase 5 run, with the frozen rule")
    ap.add_argument("--frozen-rule", type=Path, help="Phase 4 frozen_rule json (required for --split test)")
    a = ap.parse_args()
    if a.split == "test":
        if not a.frozen_rule:
            ap.error("--split test needs --frozen-rule: the test set is scored once, with the frozen rule")
        frozen = json.loads(a.frozen_rule.read_text())["frozen_rule"]
        if frozen["rule"] != "max_prob":
            ap.error("This evaluator implements the max_prob rule only")
        a.system_threshold = float(frozen["threshold"])
        print("frozen rule:", frozen["rule"], "threshold", a.system_threshold)

    import torch
    from PIL import Image
    from ultralytics import YOLO
    from .cls_utils import CLASS_NAMES, CLASS_NAMES_3, build_model, eval_transform

    if a.out.exists():
        ap.error("Output exists; choose a fresh directory")
    names = [d[0] for d in a.detector]
    for cname, parts in a.combine:
        if cname in names or any(det not in names for det, _ in parts):
            ap.error(f"--combine {cname}: unknown detector or duplicate name")
    classify_rank = max(a.max_boxes, a.classify_boxes)
    val, paths, counts = validation_cohort(a.manifest, a.raw_root, a.split)
    print(f"{a.split} cohort:", counts, "expected (val):", EXPECTED)

    device = torch.device(a.device or ("cuda" if torch.cuda.is_available() else "cpu"))
    det_device = (device.index or 0) if device.type == "cuda" else "cpu"
    ckpt = torch.load(a.classifier, map_location="cpu", weights_only=True)
    outputs = int(ckpt.get("outputs", 1))
    if ckpt.get("class_names", CLASS_NAMES) != (CLASS_NAMES_3 if outputs == 3 else CLASS_NAMES):
        raise ValueError("Classifier class order differs from the pipeline")
    classifier = build_model(pretrained=False, outputs=outputs)
    classifier.load_state_dict(ckpt["model"])
    classifier.to(device).eval()
    transform = eval_transform(ckpt.get("img_size", 380))
    from .tiling import TiledDetector
    detectors = [(name, TiledDetector(YOLO(str(path)), size=size, max_passes=128) if tiled else YOLO(str(path)),
                  size, file_sha256(path), tiled) for name, path, size, tiled in a.detector]

    rows = []
    with torch.no_grad():
        for i, (mammogram, path) in enumerate(sorted(paths.items()), start=1):
            gray = load_gray(path)
            H, W = gray.shape
            enh = apply_clahe(gray)
            image = to_3ch(enh)
            for name, model, size, _, _ in detectors:
                res = model.predict(image, imgsz=size, conf=a.save_conf, device=det_device,
                                    verbose=False, max_det=300)[0]
                xyxy = res.boxes.xyxy.cpu().numpy()
                confs = res.boxes.conf.cpu().numpy()
                classes = res.boxes.cls.cpu().numpy().astype(int)
                for rank, j in enumerate(confs.argsort()[::-1], start=1):
                    probability = normal = np.nan
                    if confs[j] >= a.conf and rank <= classify_rank:
                        x1, y1, x2, y2 = pad_box(xyxy[j], W, H, pad=0.10)
                        crop = Image.fromarray(enh[y1:y2, x1:x2]).convert("RGB")
                        logits = classifier(transform(crop).unsqueeze(0).to(device))
                        if outputs == 1:
                            probability = torch.sigmoid(logits).item()
                        else:
                            soft = torch.softmax(logits, dim=1)[0]
                            probability, normal = soft[1].item(), soft[2].item()
                    rows.append({"detector": name, "mammogram": mammogram, "rank": rank,
                                 "x1": float(xyxy[j][0]), "y1": float(xyxy[j][1]),
                                 "x2": float(xyxy[j][2]), "y2": float(xyxy[j][3]),
                                 "confidence": float(confs[j]), "box_class": int(classes[j]),
                                 "malignant_probability": probability, "normal_probability": normal})
            if i % 25 == 0:
                print(f"{i}/{len(paths)} mammograms")

    boxes = pd.DataFrame(rows, columns=["detector", "mammogram", "rank", "x1", "y1", "x2", "y2",
                                        "confidence", "box_class", "malignant_probability",
                                        "normal_probability"])
    for cname, parts in a.combine:
        boxes = pd.concat([boxes, combine_boxes(boxes, cname, parts, a.combine_iou)], ignore_index=True)
    metrics = summarize(val, boxes, names + [c[0] for c in a.combine], a.conf, a.max_boxes, a.system_threshold)
    a.out.mkdir(parents=True)
    boxes.to_csv(a.out / "boxes.csv", index=False)
    val.groupby("mammogram").label.apply(lambda x: int(x.eq("malignant").any())).rename("truth") \
        .to_csv(a.out / "truth.csv")
    report = {"split": a.split, "cohort": counts,
              "cohort_matches_expected": counts == EXPECTED if a.split == "val" else None,
              "rule": {"conf": a.conf, "max_boxes": a.max_boxes, "score": "max malignant probability",
                       "system_threshold": a.system_threshold, "match_iou": 0.5},
              "classifier_sha256": file_sha256(a.classifier),
              "detectors": {name: {"imgsz": size, "tiled": tiled, "sha256": digest}
                            for name, _, size, digest, tiled in detectors},
              "combinations": {cname: [[det, sorted(cls) if cls else "all"] for det, cls in parts]
                               for cname, parts in a.combine},
              "combine_iou": a.combine_iou, "classify_boxes": classify_rank,
              "results": metrics}
    (a.out / "metrics.json").write_text(json.dumps(report, indent=2))
    for name, m in metrics.items():
        s, d = m["whole_system"], m["detector"]
        print(f"{name:10s} system F1 {s['f1']:.4f} recall {s['sensitivity']:.4f} AUC {s['auc']:.4f} | "
              f"mass {d['mass'][0]}/{d['mass'][1]} calc {d['calc'][0]}/{d['calc'][1]} "
              f"unmatched/img {d['unmatched_per_image']:.2f} detF1 {d['detector_f1']:.4f}"
              f" unscored {d['kept_boxes_unscored']}")


if __name__ == "__main__":
    main()
