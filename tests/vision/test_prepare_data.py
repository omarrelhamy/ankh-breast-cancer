"""Builds a tiny fake CBIS-DDSM folder (with the real quirks: swapped crop/mask columns,
a series that holds both crop and mask) and checks the converted output."""

import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2] / 'src' / 'vision'
H, W = 600, 400


def uid(n):
    return f"1.3.6.1.4.1.9590.100.1.2.{n}"


def path_for(case, series):  # mimics '<case>/<study uid>/<series uid>/000000.dcm'
    return f"{case}/{uid(1)}/{uid(series)}/000000.dcm"


def make_fake(root: Path, n_patients=20):
    (root / "csv").mkdir(parents=True)
    rng = np.random.default_rng(0)
    rows = {"mass_train": [], "mass_test": [], "calc_train": [], "calc_test": []}
    counter = 1000
    for p in range(n_patients):
        kind = "mass" if p % 2 == 0 else "calc"
        split = "test" if p >= 16 else "train"
        case = f"{kind.capitalize()}-{'Test' if split == 'test' else 'Training'}_P_{p:05d}_LEFT_CC"
        full_s, crop_s, mask_s = counter, counter + 1, counter + 2
        counter += 3
        (root / "jpeg" / uid(full_s)).mkdir(parents=True)
        (root / "jpeg" / uid(crop_s)).mkdir(parents=True)
        (root / "jpeg" / uid(mask_s)).mkdir(parents=True)
        cv2.imwrite(str(root / "jpeg" / uid(full_s) / "1-1.jpg"), rng.integers(0, 255, (H, W), dtype=np.uint8))
        x1, y1, x2, y2 = 100 + p, 150 + p, 220 + p, 260 + p
        mask = np.zeros((H, W), np.uint8)
        mask[y1:y2, x1:x2] = 255
        crop = rng.integers(0, 255, (y2 - y1, x2 - x1), dtype=np.uint8)
        cv2.imwrite(str(root / "jpeg" / uid(mask_s) / "1-1.jpg"), mask)
        cv2.imwrite(str(root / "jpeg" / uid(crop_s) / "1-1.jpg"), crop)
        swapped = p % 3 == 0  # the real dataset swaps these columns in some rows
        if p % 5 == 0:  # a series holding both files
            cv2.imwrite(str(root / "jpeg" / uid(crop_s) / "1-2.jpg"), mask)
        rows[f"{kind}_{split}"].append(
            {
                "patient_id": f"P_{p:05d}",
                "breast density": 2,
                "left or right breast": "LEFT",
                "image view": "CC",
                "abnormality id": 1,
                "pathology": "MALIGNANT" if p % 2 else "BENIGN_WITHOUT_CALLBACK",
                "image file path": path_for(case, full_s),
                "cropped image file path": path_for(case, mask_s if swapped else crop_s),
                "ROI mask file path": path_for(case, crop_s if swapped else mask_s),
            }
        )
    for name, r in rows.items():
        pd.DataFrame(r).to_csv(
            root / "csv" / f"{name.split('_')[0]}_case_description_{name.split('_')[1]}_set.csv", index=False
        )


def test_prepare_data(tmp_path):
    root, out = tmp_path / "kaggle", tmp_path / "data"
    make_fake(root)
    r = subprocess.run(
        [sys.executable, str(ROOT / "prepare_data.py"), "--root", str(root), "--out", str(out)],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    from baseline import audit_prepared

    m = audit_prepared(out)
    assert len(m) == 20 and set(m.split) == {"train", "val", "test"}
    # patient-level split: no patient in more than one split
    assert m.groupby("patient_id").split.nunique().max() == 1
    # boxes recovered from masks despite swapped columns
    p0 = m[m.patient_id == "P_00000"].iloc[0]
    assert (p0.x1, p0.y1, p0.x2, p0.y2) == (100, 150, 220, 260)
    # YOLO labels are normalised and the yaml points at an existing folder
    for row in m.itertuples():
        lab = (out / "detector" / "labels" / row.split / f"{row.image_uid}.txt").read_text().split()
        assert lab[0] == ("0" if row.abnormality_type == "mass" else "1")
        assert all(0 <= float(v) <= 1 for v in lab[1:])
    yaml = (out / "detector" / "dataset.yaml").read_text()
    assert "0: mass" in yaml and "1: calcification" in yaml
    # full resolution by default: detector image keeps the source size
    img = cv2.imread(str(next((out / "detector" / "images" / "test").glob("*.jpg"))), cv2.IMREAD_GRAYSCALE)
    assert img.shape == (H, W)
    # crops exist in both class folders
    n_ben = len(list((out / "classifier").rglob("benign/*.jpg")))
    n_mal = len(list((out / "classifier").rglob("malignant/*.jpg")))
    assert n_ben == 10 and n_mal == 10
    # An orphaned detector file would be read by YOLO despite being absent from the manifest.
    (out / "detector" / "images" / "train" / "stale.jpg").touch()
    with pytest.raises(ValueError, match="differs from the manifest"):
        audit_prepared(out)


def test_pad_box():
    from common import pad_box

    x1, y1, x2, y2 = pad_box((10, 10, 20, 20), 100, 100, pad=0.1, min_size=64)
    assert x1 >= 0 and y1 >= 0 and x2 <= 100 and y2 <= 100 and (x2 - x1) >= 40


def run_prepare(root, out, *extra):
    r = subprocess.run(
        [sys.executable, str(ROOT / "prepare_data.py"), "--root", str(root), "--out", str(out), *extra],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    return r


def test_split_manifest_is_reused_exactly(tmp_path):
    import json

    root = tmp_path / "kaggle"
    make_fake(root)
    run_prepare(root, tmp_path / "old", "--max-side", "300", "--detector-classes", "one", "--seed", "7")
    old = pd.read_csv(tmp_path / "old" / "manifest.csv", dtype=str)
    # a different seed would normally draw a different validation set
    run_prepare(root, tmp_path / "new", "--seed", "123", "--split-manifest", str(tmp_path / "old" / "manifest.csv"))
    new = pd.read_csv(tmp_path / "new" / "manifest.csv", dtype=str)
    assert dict(zip(old.patient_id, old.split)) == dict(zip(new.patient_id, new.split))
    diff = json.loads((tmp_path / "new" / "split_diff.json").read_text())
    assert diff["patients_identical"] is True
    assert all(v["lesions_old"] == v["lesions_new"] for v in diff["splits"].values())
    # old one-class, 300 px data is unchanged in meaning; new data is full size with two classes
    small = cv2.imread(
        str(next((tmp_path / "old" / "detector" / "images" / "train").glob("*.jpg"))), cv2.IMREAD_GRAYSCALE
    )
    assert max(small.shape) == 300
    assert "0: lesion" in (tmp_path / "old" / "detector" / "dataset.yaml").read_text()


def test_split_manifest_excludes_unknown_patients(tmp_path):
    root = tmp_path / "kaggle"
    make_fake(root)
    run_prepare(root, tmp_path / "old")
    old = pd.read_csv(tmp_path / "old" / "manifest.csv", dtype=str)
    dropped = old.patient_id.iloc[0]
    old[old.patient_id != dropped].to_csv(tmp_path / "partial.csv", index=False)
    run_prepare(root, tmp_path / "new", "--split-manifest", str(tmp_path / "partial.csv"))
    new = pd.read_csv(tmp_path / "new" / "manifest.csv", dtype=str)
    assert dropped not in set(new.patient_id) and len(new) == len(old) - 1


def test_compare_splits_reports_moved_patient(tmp_path):
    from prepare_data import compare_splits

    pd.DataFrame({"split": ["train", "val"], "patient_id": ["A", "B"], "image_uid": ["1", "2"]}).to_csv(
        tmp_path / "o.csv", index=False
    )
    pd.DataFrame({"split": ["train", "train"], "patient_id": ["A", "B"], "image_uid": ["1", "2"]}).to_csv(
        tmp_path / "n.csv", index=False
    )
    d = compare_splits(tmp_path / "o.csv", tmp_path / "n.csv")
    assert d["patients_identical"] is False
    assert d["splits"]["val"]["patients_missing_in_new"] == ["B"]
