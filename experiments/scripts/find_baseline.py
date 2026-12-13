"""Find the optional Nov 2026 baseline checkpoints by SHA-256 and copy them out.

The baseline (YOLOv8s at 1024 px + EfficientNet-B4) lives in a private Kaggle
dataset ("ankh-baseline-models", a zip with models/detector_best.pt and
models/classifier_best.pt). It is only used to compare new systems against the
old one, so a missing baseline is reported and never stops a phase.

    python experiments/scripts/find_baseline.py --search /kaggle/input --dest /kaggle/temp/baseline
"""
import argparse
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from vision.baseline import CHECKPOINTS, sha256  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--search", type=Path, required=True, help="folder to search (recursively)")
    ap.add_argument("--dest", type=Path, required=True, help="where detector.pt and classifier.pt go")
    a = ap.parse_args()
    wanted = {digest: name for name, (_, digest) in CHECKPOINTS.items()}
    a.dest.mkdir(parents=True, exist_ok=True)
    files = [p for p in a.search.rglob("*") if p.is_file()] if a.search.is_dir() else []
    # Zips (the Kaggle dataset stores the Drive zip as a file named "download").
    for z in files:
        if "baseline" in str(z).lower() and z.suffix != ".pt" and zipfile.is_zipfile(z):
            with zipfile.ZipFile(z) as archive:
                for member in archive.namelist():
                    if member.endswith(".pt"):
                        archive.extract(member, a.dest / "zip")
    found = {}
    for path in [*(p for p in files if p.suffix == ".pt"), *(a.dest / "zip").rglob("*.pt")]:
        name = wanted.get(sha256(path))
        if name and name not in found:
            found[name] = path
            shutil.copyfile(path, a.dest / f"{name}.pt")
            print(f"verified baseline {name}: {path}")
    missing = sorted(set(CHECKPOINTS) - set(found))
    if missing:
        print(f"baseline not found ({', '.join(missing)}): old-system comparison is skipped")


if __name__ == "__main__":
    main()
