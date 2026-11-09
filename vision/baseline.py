"""Read-only checks for the archived Ankh imaging baseline."""
import hashlib
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

import pandas as pd

MANIFEST_SHA256 = "c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925"
CHECKPOINTS = {
    "detector": (
        "detector/yolov8s_baseline_v1/weights/best.pt",
        "108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5",
    ),
    "classifier": (
        "classifier/efficientnet_b4_baseline_v1/best.pt",
        "7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa",
    ),
}


def sha256(path):
    with Path(path).open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def verify_checkpoints(root):
    paths = {}
    for model, (relative, expected) in CHECKPOINTS.items():
        path = Path(root) / relative
        if sha256(path) != expected:
            raise ValueError(f"Historical {model} checkpoint hash mismatch")
        paths[model] = path
    return paths


def audit_prepared(root, expected_hash=None):
    root = Path(root)
    manifest_path = root / "manifest.csv"
    audit = json.loads((root / "split_audit.json").read_text())
    digest = sha256(manifest_path)
    if digest != audit["manifest_sha256"] or (expected_hash and digest != expected_hash):
        raise ValueError("Prepared manifest hash mismatch")
    manifest = pd.read_csv(manifest_path, dtype={"image_uid": str, "patient_id": str})
    keys = ["image_uid", "patient_id", "split", "label"]
    if manifest.empty or manifest[keys].isna().any().any():
        raise ValueError("Prepared manifest is empty or contains missing identifiers or labels")
    if set(manifest.split) != {"train", "val", "test"} or set(manifest.label) != {"benign", "malignant"}:
        raise ValueError("Unexpected prepared splits or labels")
    if (manifest.groupby("patient_id").split.nunique() > 1).any():
        raise ValueError("Patient leakage across prepared splits")
    if (manifest.groupby("image_uid")[["split", "patient_id"]].nunique() > 1).any().any():
        raise ValueError("An image maps to multiple patients or splits")
    if not (root / "detector/dataset.yaml").is_file():
        raise FileNotFoundError("Detector dataset.yaml is missing")

    for split, rows in manifest.groupby("split"):
        expected_images = set(rows.image_uid)
        for folder, suffix in (("images", ".jpg"), ("labels", ".txt")):
            actual = {p.stem for p in (root / "detector" / folder / split).glob(f"*{suffix}")}
            if actual != expected_images:
                raise ValueError(f"Detector {split}/{folder} differs from the manifest")
        for label in ("benign", "malignant"):
            crops = list((root / "classifier" / split / label).glob("*.jpg"))
            expected = rows.loc[rows.label.eq(label), "image_uid"].value_counts().to_dict()
            actual = pd.Series([p.stem.rsplit("_", 1)[0] for p in crops], dtype=str).value_counts().to_dict()
            if actual != expected:
                raise ValueError(f"Classifier {split}/{label} differs from the manifest")
    return manifest


def restore_prepared(archive, destination):
    """Extract into a staging directory and expose it only after the audit passes."""
    destination = Path(destination)
    if destination.exists():
        return audit_prepared(destination, MANIFEST_SHA256)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        staging = Path(temp) / "prepared"
        with zipfile.ZipFile(archive) as source:
            for member in source.infolist():
                if not (staging / member.filename).resolve().is_relative_to(staging):
                    raise ValueError("Archive contains a path outside the destination")
            source.extractall(staging)
        manifest = audit_prepared(staging, MANIFEST_SHA256)
        shutil.move(staging, destination)
    return manifest
