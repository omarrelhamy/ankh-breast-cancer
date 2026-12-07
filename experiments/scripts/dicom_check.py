"""Phase 1 DICOM check: does the Kaggle JPEG conversion lose calcification detail?

Downloads about 20 original CBIS-DDSM full-mammogram DICOM series from TCIA (public
collection, no login) and compares them with the Kaggle JPEGs of the same series:
bit depth, number of grey levels, and fine detail inside calcification boxes.

Fine detail = variance of the Laplacian inside the lesion box after scaling each image
to 0..1. A JPEG/DICOM ratio near 1 means the speck detail survives the conversion.

Usage (from the repository root, after prepare_data.py):
  python experiments/scripts/dicom_check.py --manifest OUT/manifest.csv \
      --jpeg-root KAGGLE/jpeg --out OUT/dicom_check.json --n 20
Needs pydicom (e.g. `uv run --with pydicom ...`). Uses only train/val images.
"""
import argparse
import io
import json
import urllib.request
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

TCIA = "https://services.cancerimagingarchive.net/nbia-api/services/v1/getImage?SeriesInstanceUID={}"


def detail(img, box):
    x1, y1, x2, y2 = box
    roi = img[y1:y2, x1:x2].astype(np.float64)
    if roi.size == 0:
        return float("nan")
    lo, hi = np.percentile(img, [0.5, 99.5])
    roi = np.clip((roi - lo) / max(hi - lo, 1e-9), 0, 1)
    return float(cv2.Laplacian(roi, cv2.CV_64F).var())


def fetch_dicom(uid, timeout=120):
    import pydicom
    with urllib.request.urlopen(TCIA.format(uid), timeout=timeout) as response:
        payload = response.read()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = [n for n in archive.namelist() if n.lower().endswith(".dcm")]
        if not names:
            raise ValueError("no DICOM file in TCIA response")
        return pydicom.dcmread(io.BytesIO(archive.read(names[0])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--jpeg-root", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    m = pd.read_csv(a.manifest, dtype={"image_uid": str, "patient_id": str})
    calc = m[m.abnormality_type.eq("calc") & m.split.isin(["train", "val"])]
    picks = calc.drop_duplicates("image_uid").sample(n=min(a.n, calc.image_uid.nunique()), random_state=a.seed)

    rows = []
    for r in picks.itertuples():
        row = {"image_uid": r.image_uid, "split": r.split}
        try:
            jpg_path = sorted((a.jpeg_root / r.image_uid).glob("*.jp*g"))[0]
            jpg = cv2.imread(str(jpg_path), cv2.IMREAD_UNCHANGED)
            ds = fetch_dicom(r.image_uid)
            dcm = ds.pixel_array
            if getattr(ds, "PhotometricInterpretation", "") == "MONOCHROME1":
                dcm = dcm.max() - dcm
            row.update(dicom_bits_stored=int(ds.BitsStored), dicom_shape=list(dcm.shape), jpeg_shape=list(jpg.shape),
                       dicom_grey_levels=int(np.unique(dcm).size), jpeg_grey_levels=int(np.unique(jpg).size))
            if dcm.shape != jpg.shape:
                jpg = cv2.resize(jpg, (dcm.shape[1], dcm.shape[0]), interpolation=cv2.INTER_LINEAR)
                row["resized_jpeg_to_dicom"] = True
            sy, sx = dcm.shape[0] / r.H, dcm.shape[1] / r.W
            box = (int(r.x1 * sx), int(r.y1 * sy), int(r.x2 * sx), int(r.y2 * sy))
            d_dcm, d_jpg = detail(dcm, box), detail(jpg, box)
            box_dcm = dcm[box[1]:box[3], box[0]:box[2]]
            box_jpg = jpg[box[1]:box[3], box[0]:box[2]]
            row.update(detail_dicom=d_dcm, detail_jpeg=d_jpg, detail_ratio=d_jpg / d_dcm if d_dcm else None,
                       box_grey_levels_dicom=int(np.unique(box_dcm).size), box_grey_levels_jpeg=int(np.unique(box_jpg).size),
                       status="ok")
        except Exception as error:  # a failed download is logged, never guessed
            row.update(status="failed", error=f"{type(error).__name__}: {error}"[:300])
        rows.append(row)
        print(row["image_uid"][-12:], row["status"], {k: row[k] for k in ("detail_ratio",) if k in row})

    ok = [r for r in rows if r["status"] == "ok"]
    summary = {"requested": len(rows), "compared": len(ok)}
    if ok:
        ratios = np.array([r["detail_ratio"] for r in ok if r["detail_ratio"] is not None])
        summary.update(
            dicom_bits_stored=sorted({r["dicom_bits_stored"] for r in ok}),
            median_grey_levels_in_box_dicom=float(np.median([r["box_grey_levels_dicom"] for r in ok])),
            median_grey_levels_in_box_jpeg=float(np.median([r["box_grey_levels_jpeg"] for r in ok])),
            median_detail_ratio_jpeg_over_dicom=float(np.median(ratios)) if ratios.size else None,
            min_detail_ratio=float(ratios.min()) if ratios.size else None)
        summary["finding"] = (
            f"Original DICOMs store {summary['dicom_bits_stored']} bits; the Kaggle JPEGs store 8 bits. "
            f"Inside {len(ok)} calcification boxes the JPEG keeps a median {summary['median_detail_ratio_jpeg_over_dicom']:.2f}x "
            f"of the DICOM fine detail (grey levels {summary['median_grey_levels_in_box_jpeg']:.0f} vs "
            f"{summary['median_grey_levels_in_box_dicom']:.0f}).")
    else:
        summary["finding"] = "DICOM check could not run: no TCIA series downloaded. See per-image errors."
    a.out.write_text(json.dumps({"summary": summary, "images": rows}, indent=2))
    print("\n" + summary["finding"])


if __name__ == "__main__":
    main()
