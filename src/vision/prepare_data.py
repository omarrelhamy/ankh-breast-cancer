"""Convert the Kaggle CBIS-DDSM JPEG dataset into two training sets:

  out/detector/   YOLO format (images/, labels/, dataset.yaml)  -> Stage 1 (YOLOv8)
                  two classes by default: 0 = mass, 1 = calcification
  out/classifier/ ImageFolder format (split/benign|malignant)   -> Stage 2 (EfficientNet-B4)
  out/manifest.csv  one row per lesion (split, patient, label, bbox)

Expected input layout (Kaggle "cbis-ddsm-breast-cancer-image-dataset"):
  <root>/csv/{mass,calc}_case_description_{train,test}_set.csv
  <root>/jpeg/<SeriesInstanceUID>/*.jpg

Detector images are stored at full resolution unless --max-side is given (the
original baseline used 1536). Use --split-manifest to reuse an existing patient
split exactly instead of drawing a new one.

Boxes come from the ROI mask images. Splits are by PATIENT so the same patient never
appears in both train and validation/test. Run with --inspect first to check that your
copy of the dataset matches these assumptions.
"""
from __future__ import annotations

import argparse
import json
import hashlib
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image

if __package__:
    from .common import apply_clahe, load_gray, mask_to_bbox, pad_box
else:
    from common import apply_clahe, load_gray, mask_to_bbox, pad_box

try:
    from tqdm import tqdm
except ImportError:  # tqdm is optional
    def tqdm(x, **kw):
        return x

DETECTOR_CLASSES = {"two": {"mass": 0, "calc": 1}, "one": {"mass": 0, "calc": 0}}
DETECTOR_NAMES = {"two": ["mass", "calcification"], "one": ["lesion"]}

CASE_FILES = [f"{k}_case_description_{s}_set.csv" for k in ("mass", "calc") for s in ("train", "test")]


def assign_splits(cases, val_frac=0.15, seed=42, overlap_policy="error"):
    """Split globally by patient; test-priority preserves all official test patients."""
    if not 0 < val_frac < 1:
        raise ValueError("val_frac must be between 0 and 1")
    cases = cases.copy()
    labels = cases.pathology.astype(str).str.strip().str.upper()
    mapping = {"BENIGN": 0, "BENIGN_WITHOUT_CALLBACK": 0, "MALIGNANT": 1}
    unknown = sorted(set(labels) - set(mapping))
    if unknown:
        raise ValueError(f"Unexpected pathology values: {unknown}")
    cases["label"] = labels.map(mapping)
    if cases.patient_id.isna().any() or cases.patient_id.astype(str).str.strip().eq("").any():
        raise ValueError("Missing patient_id")
    if not set(cases.official_split).issubset({"train", "test"}):
        raise ValueError("Unknown official split")
    if cases.full_uid.isna().any() or cases.full_uid.astype(str).str.strip().eq("").any():
        raise ValueError("Missing mammogram image UID")
    conflict = cases.groupby("full_uid").official_split.nunique()
    if (conflict > 1).any():
        raise ValueError("A mammogram image has conflicting official splits")
    if (cases.groupby("full_uid").patient_id.nunique() > 1).any():
        raise ValueError("A mammogram image maps to multiple patients")
    train = set(cases.loc[cases.official_split.eq("train"), "patient_id"])
    test = set(cases.loc[cases.official_split.eq("test"), "patient_id"])
    overlap = sorted(train & test)
    if overlap and overlap_policy == "error":
        raise ValueError(f"{len(overlap)} patients overlap official train/test: {overlap}. "
                         "Review and explicitly select --overlap-policy test-priority to keep all their rows in test.")
    if overlap_policy not in {"error", "test-priority"}:
        raise ValueError("Unknown overlap policy")
    eligible = np.array(sorted(train - test))
    if len(eligible) < 2:
        raise ValueError("Need at least two non-test patients")
    np.random.default_rng(seed).shuffle(eligible)
    n_val = min(len(eligible) - 1, max(1, int(round(len(eligible) * val_frac))))
    val = set(eligible[:n_val])
    cases["split"] = np.where(cases.patient_id.isin(test), "test",
                              np.where(cases.patient_id.isin(val), "val", "train"))
    assert cases.groupby("patient_id").split.nunique().max() == 1
    return cases, {"seed": seed, "val_frac": val_frac, "overlap_policy": overlap_policy,
                   "overlap_patients": overlap, "reassigned_source_train_rows": int(
                       (cases.official_split.eq("train") & cases.patient_id.isin(test)).sum())}


def splits_from_manifest(cases, manifest_path):
    """Reuse the patient split of an existing manifest exactly.

    Patients absent from the old manifest get split "excluded" and are not written,
    so the new data can never move a patient across splits."""
    old = pd.read_csv(manifest_path, dtype={"patient_id": str, "image_uid": str})
    if not {"patient_id", "split"} <= set(old.columns):
        raise ValueError("Split manifest needs patient_id and split columns")
    per_patient = old.groupby("patient_id").split.nunique()
    if (per_patient > 1).any():
        raise ValueError("Split manifest puts a patient in more than one split")
    mapping = old.drop_duplicates("patient_id").set_index("patient_id").split
    cases = cases.copy()
    labels = cases.pathology.astype(str).str.strip().str.upper()
    mapping_label = {"BENIGN": 0, "BENIGN_WITHOUT_CALLBACK": 0, "MALIGNANT": 1}
    unknown = sorted(set(labels) - set(mapping_label))
    if unknown:
        raise ValueError(f"Unexpected pathology values: {unknown}")
    cases["label"] = labels.map(mapping_label)
    cases["split"] = cases.patient_id.astype(str).map(mapping).fillna("excluded")
    return cases, {"split_source": str(manifest_path),
                   "split_source_sha256": hashlib.sha256(Path(manifest_path).read_bytes()).hexdigest(),
                   "excluded_patients": sorted(cases.loc[cases.split.eq("excluded"), "patient_id"].astype(str).unique())}


def compare_splits(old_manifest, new_manifest):
    """Patient, image and lesion counts per split, old against new."""
    old = pd.read_csv(old_manifest, dtype={"patient_id": str, "image_uid": str})
    new = pd.read_csv(new_manifest, dtype={"patient_id": str, "image_uid": str})
    report = {"splits": {}}
    for split in ("train", "val", "test"):
        o, n = old[old.split.eq(split)], new[new.split.eq(split)]
        op, np_ = set(o.patient_id), set(n.patient_id)
        report["splits"][split] = {
            "patients_old": len(op), "patients_new": len(np_),
            "images_old": o.image_uid.nunique(), "images_new": n.image_uid.nunique(),
            "lesions_old": len(o), "lesions_new": len(n),
            "patients_missing_in_new": sorted(op - np_), "patients_added_in_new": sorted(np_ - op)}
    report["patients_identical"] = all(not v["patients_missing_in_new"] and not v["patients_added_in_new"]
                                       for v in report["splits"].values())
    return report


def norm_cols(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    return df


def load_cases(csv_dir: Path) -> pd.DataFrame:
    frames = []
    for name in CASE_FILES:
        p = csv_dir / name
        if not p.exists():
            print(f"[warn] missing {p}", file=sys.stderr)
            continue
        df = norm_cols(pd.read_csv(p))
        df["abnormality_type"] = "mass" if name.startswith("mass") else "calc"
        df["official_split"] = "train" if "_train_" in name else "test"
        frames.append(df)
    if not frames:
        raise SystemExit(f"No case CSVs found in {csv_dir}. Found: {sorted(x.name for x in csv_dir.glob('*'))}")
    cases = pd.concat(frames, ignore_index=True)
    need = {"patient_id", "pathology", "image_file_path", "cropped_image_file_path", "roi_mask_file_path"}
    missing = need - set(cases.columns)
    if missing:
        raise SystemExit(f"CSV is missing expected columns {sorted(missing)}. Columns: {list(cases.columns)}")
    return cases


def series_uid(path_str: str) -> str:
    """CBIS-DDSM paths end in <study UID>/<series UID>/<file>.dcm; the jpeg folder is the series UID."""
    return str(path_str).strip().replace("\\", "/").split("/")[-2]


def list_images(folder: Path):
    if not folder.is_dir():
        return []
    return sorted([*folder.glob("*.jpg"), *folder.glob("*.jpeg"), *folder.glob("*.png")])


def find_mask(row, jpeg_dir: Path, full_hw, stats: dict):
    """Return the ROI mask as a full-size uint8 array, or None.

    In CBIS-DDSM the 'cropped image' and 'ROI mask' columns are sometimes swapped and a
    series can hold both files, so we look in both folders and pick the image whose size
    equals the full mammogram. If none matches exactly we fall back to the largest
    candidate from the mask column, resized with nearest-neighbour."""
    H, W = full_hw
    cols = ["roi_mask_file_path", "cropped_image_file_path"]
    candidates = []
    for col in cols:
        for f in list_images(jpeg_dir / series_uid(row[col])):
            with Image.open(f) as im:
                candidates.append((f, im.size, col))  # PIL size = (w, h)
    for f, (w, h), _ in candidates:
        if (h, w) == (H, W):
            return load_gray(f)
    mask_cands = [(f, s) for f, s, c in candidates if c == "roi_mask_file_path"]
    if mask_cands:
        f, (w, h) = max(mask_cands, key=lambda t: t[1][0] * t[1][1])
        if w * h >= 0.5 * W * H:
            stats["mask_resized"] += 1
            return cv2.resize(load_gray(f), (W, H), interpolation=cv2.INTER_NEAREST)
    return None


def inspect(root: Path):
    cases = load_cases(root / "csv")
    print(f"Rows: {len(cases)}  columns: {list(cases.columns)}")
    print(cases.groupby(["abnormality_type", "official_split"]).size())
    print(cases["pathology"].value_counts())
    jpeg = root / "jpeg"
    print(f"jpeg dir exists: {jpeg.is_dir()}")
    for _, r in cases.head(5).iterrows():
        full = list_images(jpeg / series_uid(r["image_file_path"]))
        print(r["patient_id"], "full:", [f.name for f in full],
              "| mask dir:", len(list_images(jpeg / series_uid(r["roi_mask_file_path"]))),
              "| crop dir:", len(list_images(jpeg / series_uid(r["cropped_image_file_path"]))))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, required=True, help="Kaggle dataset folder (contains csv/ and jpeg/)")
    ap.add_argument("--out", type=Path, default=Path("data"))
    ap.add_argument("--max-side", type=int, default=0,
                    help="longest side of the detector images; 0 keeps full resolution (baseline used 1536)")
    ap.add_argument("--detector-classes", choices=["two", "one"], default="two",
                    help="two: 0=mass, 1=calcification; one: single 'lesion' class (baseline)")
    ap.add_argument("--split-manifest", type=Path,
                    help="existing manifest.csv whose patient split is reused exactly")
    ap.add_argument("--val-frac", type=float, default=0.15, help="share of TRAIN patients used for validation")
    ap.add_argument("--crop-pad", type=float, default=0.10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--limit", type=int, default=0, help="debug: process only N images")
    ap.add_argument("--inspect", action="store_true", help="print dataset checks and exit")
    ap.add_argument("--overlap-policy", choices=["error", "test-priority"], default="error")
    if __package__:
        from .config import parse_args
    else:
        from config import parse_args
    a = parse_args(ap)

    if a.inspect:
        return inspect(a.root)

    missing = [name for name in CASE_FILES if not (a.root / "csv" / name).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing case tables: {', '.join(missing)}")
    cases = load_cases(a.root / "csv")
    jpeg = a.root / "jpeg"
    cases["full_uid"] = cases["image_file_path"].map(series_uid)
    if a.split_manifest:
        cases, split_audit = splits_from_manifest(cases, a.split_manifest)
    else:
        cases, split_audit = assign_splits(cases, a.val_frac, a.seed, a.overlap_policy)
    split_audit.update(max_side=a.max_side, detector_classes=DETECTOR_NAMES[a.detector_classes])
    class_ids = DETECTOR_CLASSES[a.detector_classes]
    if a.out.exists() and any(a.out.iterdir()):
        raise ValueError("Output is not empty; choose a fresh directory to avoid stale samples")

    for sub in ("train", "val", "test"):
        (a.out / "detector" / "images" / sub).mkdir(parents=True, exist_ok=True)
        (a.out / "detector" / "labels" / sub).mkdir(parents=True, exist_ok=True)
        for cls in ("benign", "malignant"):
            (a.out / "classifier" / sub / cls).mkdir(parents=True, exist_ok=True)

    stats = {"images": 0, "lesions": 0, "skipped_no_full": 0, "skipped_no_mask": 0, "mask_resized": 0,
             "excluded_images": 0}
    manifest = []
    groups = list(cases.groupby("full_uid"))
    if a.limit:
        groups = groups[: a.limit]

    for uid, g in tqdm(groups, desc="images"):
        split = g["split"].iloc[0]
        if split == "excluded":
            stats["excluded_images"] += 1
            continue
        files = list_images(jpeg / uid)
        if not files:
            stats["skipped_no_full"] += 1
            continue
        gray = load_gray(files[0])
        H, W = gray.shape
        enh = apply_clahe(gray)
        label_lines = []
        for i, (_, r) in enumerate(g.iterrows()):
            mask = find_mask(r, jpeg, (H, W), stats)
            box = mask_to_bbox(mask) if mask is not None else None
            if box is None:
                stats["skipped_no_mask"] += 1
                continue
            x1, y1, x2, y2 = box
            cls_id = class_ids[r["abnormality_type"]]
            label_lines.append(f"{cls_id} {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}")
            cx1, cy1, cx2, cy2 = pad_box(box, W, H, pad=a.crop_pad)
            cls = "malignant" if r["label"] == 1 else "benign"
            cv2.imwrite(str(a.out / "classifier" / split / cls / f"{uid}_{i}.jpg"),
                        enh[cy1:cy2, cx1:cx2], [cv2.IMWRITE_JPEG_QUALITY, 95])
            manifest.append(dict(split=split, image_uid=uid, patient_id=r["patient_id"], label=cls,
                                 abnormality_type=r["abnormality_type"], x1=x1, y1=y1, x2=x2, y2=y2, W=W, H=H))
            stats["lesions"] += 1
        if not label_lines:
            continue
        scale = min(1.0, a.max_side / max(H, W)) if a.max_side else 1.0
        det_img = enh if scale == 1.0 else cv2.resize(enh, (round(W * scale), round(H * scale)), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(a.out / "detector" / "images" / split / f"{uid}.jpg"), det_img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        (a.out / "detector" / "labels" / split / f"{uid}.txt").write_text("\n".join(label_lines) + "\n")
        stats["images"] += 1

    pd.DataFrame(manifest).to_csv(a.out / "manifest.csv", index=False)
    split_audit["manifest_sha256"] = hashlib.sha256((a.out / "manifest.csv").read_bytes()).hexdigest()
    split_audit["stats"] = stats
    (a.out / "split_audit.json").write_text(json.dumps(split_audit, indent=2))
    det = (a.out / "detector").resolve()
    names = "".join(f"  {i}: {n}\n" for i, n in enumerate(DETECTOR_NAMES[a.detector_classes]))
    (det / "dataset.yaml").write_text(
        f"path: {det}\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n{names}")
    if a.split_manifest:
        diff = compare_splits(a.split_manifest, a.out / "manifest.csv")
        (a.out / "split_diff.json").write_text(json.dumps(diff, indent=2))
        print("\n=== split check against", a.split_manifest, "===")
        for split, v in diff["splits"].items():
            print(f"{split:5s} patients {v['patients_old']} -> {v['patients_new']}  "
                  f"images {v['images_old']} -> {v['images_new']}  lesions {v['lesions_old']} -> {v['lesions_new']}")
        print("patients identical per split:", diff["patients_identical"])

    print("\n=== summary ===")
    print(stats)
    if manifest:
        m = pd.DataFrame(manifest)
        print(m.groupby(["split", "label"]).size().unstack(fill_value=0))
    print(f"detector config: {det / 'dataset.yaml'}")


if __name__ == "__main__":
    main()
