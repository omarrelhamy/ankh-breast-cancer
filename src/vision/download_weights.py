"""Download the final imaging weights (GitHub release imaging-v1.0) and check their hashes.

    python -m vision.download_weights                  # into local/models/
    python -m vision.download_weights --out D:/models  # anywhere else

Needs only the Python standard library, so it works on Windows without the gh CLI.
File names and SHA-256 hashes come from configs/imaging-release.json; a file that is
already present with the right hash is not downloaded again. A wrong hash deletes the
download and stops with an error.
"""
import argparse
import hashlib
import json
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RELEASE_URL = "https://github.com/omarrelhamy/ankh-breast-cancer/releases/download/imaging-v1.0"
MODELS = ("mass_detector", "calc_detector", "classifier")
OPTIONAL = ("segmenter",)  # lesion outlines (Phase 6); fetched when the config lists it


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def release_files(config):
    """(file name, sha256) for each model in the release config."""
    cfg = json.loads(Path(config).read_text())
    return [(Path(cfg[m]["path"]).name, cfg[m]["sha256"]) for m in MODELS + OPTIONAL if m in cfg]


def download(url, dest):
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    tmp.replace(dest)


def fetch(out, config=ROOT / "configs" / "imaging-release.json", base_url=RELEASE_URL):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, expected in release_files(config):
        dest = out / name
        if dest.exists() and sha256(dest) == expected:
            print(f"ok (already present)  {name}")
            continue
        print(f"downloading {name} ...", flush=True)
        download(f"{base_url}/{name}", dest)
        got = sha256(dest)
        if got != expected:
            dest.unlink()
            raise SystemExit(f"hash mismatch for {name}: expected {expected}, got {got}")
        print(f"ok (sha256 verified)  {name}  {dest.stat().st_size / 1e6:.1f} MB")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "local" / "models")
    ap.add_argument("--config", type=Path, default=ROOT / "configs" / "imaging-release.json")
    ap.add_argument("--base-url", default=RELEASE_URL)
    a = ap.parse_args(argv)
    out = fetch(a.out, a.config, a.base_url)
    print(f"All weights verified in {out}")


if __name__ == "__main__":
    sys.exit(main())
