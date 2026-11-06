"""Builds a tiny fake CBIS-DDSM folder (with the real quirks: swapped crop/mask columns,
a series that holds both crop and mask) and checks the converted output."""
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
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
        mask = np.zeros((H, W), np.uint8); mask[y1:y2, x1:x2] = 255
        crop = rng.integers(0, 255, (y2 - y1, x2 - x1), dtype=np.uint8)
        cv2.imwrite(str(root / "jpeg" / uid(mask_s) / "1-1.jpg"), mask)
        cv2.imwrite(str(root / "jpeg" / uid(crop_s) / "1-1.jpg"), crop)
        swapped = p % 3 == 0  # the real dataset swaps these columns in some rows
        if p % 5 == 0:  # a series holding both files
            cv2.imwrite(str(root / "jpeg" / uid(crop_s) / "1-2.jpg"), mask)
        rows[f"{kind}_{split}"].append({
            "patient_id": f"P_{p:05d}", "breast density": 2, "left or right breast": "LEFT", "image view": "CC",
            "abnormality id": 1, "pathology": "MALIGNANT" if p % 2 else "BENIGN_WITHOUT_CALLBACK",
            "image file path": path_for(case, full_s),
            "cropped image file path": path_for(case, mask_s if swapped else crop_s),
            "ROI mask file path": path_for(case, crop_s if swapped else mask_s),
        })
    for name, r in rows.items():
        pd.DataFrame(r).to_csv(root / "csv" / f"{name.split('_')[0]}_case_description_{name.split('_')[1]}_set.csv", index=False)


def test_prepare_data(tmp_path):
    root, out = tmp_path / "kaggle", tmp_path / "data"
    make_fake(root)
    r = subprocess.run([sys.executable, str(ROOT / "prepare_data.py"), "--root", str(root), "--out", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    m = pd.read_csv(out / "manifest.csv")
    assert len(m) == 20 and set(m.split) == {"train", "val", "test"}
    # patient-level split: no patient in more than one split
    assert m.groupby("patient_id").split.nunique().max() == 1
    # boxes recovered from masks despite swapped columns
    p0 = m[m.patient_id == "P_00000"].iloc[0]
    assert (p0.x1, p0.y1, p0.x2, p0.y2) == (100, 150, 220, 260)
    # YOLO labels are normalised and the yaml points at an existing folder
    lab = next((out / "detector" / "labels" / "test").glob("*.txt")).read_text().split()
    assert lab[0] == "0" and all(0 <= float(v) <= 1 for v in lab[1:])
    assert "names:" in (out / "detector" / "dataset.yaml").read_text()
    # crops exist in both class folders
    n_ben = len(list((out / "classifier").rglob("benign/*.jpg")))
    n_mal = len(list((out / "classifier").rglob("malignant/*.jpg")))
    assert n_ben == 10 and n_mal == 10


def test_same_seed_produces_identical_manifests(tmp_path):
    root = tmp_path / "kaggle"
    make_fake(root)
    manifests = []
    for name in ("first", "second"):
        out = tmp_path / name
        result = subprocess.run(
            [sys.executable, str(ROOT / "prepare_data.py"), "--root", str(root),
             "--out", str(out), "--seed", "42"], capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr
        manifests.append((out / "manifest.csv").read_bytes())
    assert manifests[0] == manifests[1]


@pytest.mark.parametrize("existing_output", [False, True])
def test_rejects_overlapping_patients_before_writing(tmp_path, existing_output):
    root, out = tmp_path / "kaggle", tmp_path / "data"
    make_fake(root)
    # Both IDs already occur in mass train; put them in calc test to check
    # that validation spans source types as well as official splits.
    csv = root / "csv" / "calc_case_description_test_set.csv"
    rows = pd.read_csv(csv)
    rows.loc[:, "patient_id"] = ["P_00002", "P_00000"]
    rows.to_csv(csv, index=False)
    if existing_output:
        out.mkdir()
        (out / "manifest.csv").write_text("existing output\n")
    before = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    result = subprocess.run(
        [sys.executable, str(ROOT / "prepare_data.py"), "--root", str(root),
         "--out", str(out), "--limit", "1"], capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "2 patient ID(s) occur in both official train and test sources" in result.stderr
    assert "P_00000, P_00002" in result.stderr
    after = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert after == before
    assert out.exists() == existing_output


@pytest.mark.parametrize("conflict", ["train_test", "train_val"])
def test_rejects_image_split_conflicts_before_writing(tmp_path, conflict):
    root, out = tmp_path / "kaggle", tmp_path / "data"
    make_fake(root)
    train_csv = root / "csv" / "mass_case_description_train_set.csv"
    train_rows = pd.read_csv(train_csv)
    if conflict == "train_test":
        other_csv = root / "csv" / "mass_case_description_test_set.csv"
        other_rows = pd.read_csv(other_csv)
        shared_path = train_rows.loc[0, "image file path"]
        other_rows.loc[0, "image file path"] = shared_path
    else:
        # With seed 42 and the 16 training patients, P_00006 is validation
        # while P_00000 is training. Keep their patient IDs distinct.
        other_csv = train_csv
        other_rows = train_rows
        shared_path = train_rows.loc[0, "image file path"]
        other_rows.loc[other_rows.patient_id == "P_00006", "image file path"] = shared_path
    other_rows.to_csv(other_csv, index=False)
    result = subprocess.run(
        [sys.executable, str(ROOT / "prepare_data.py"), "--root", str(root),
         "--out", str(out), "--seed", "42", "--limit", "1"],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "1 mammogram image group(s) have rows assigned to different splits" in result.stderr
    assert shared_path.split("/")[-2] in result.stderr
    assert not out.exists()


def test_pad_box():
    from common import pad_box
    x1, y1, x2, y2 = pad_box((10, 10, 20, 20), 100, 100, pad=0.1, min_size=64)
    assert x1 >= 0 and y1 >= 0 and x2 <= 100 and y2 <= 100 and (x2 - x1) >= 40
