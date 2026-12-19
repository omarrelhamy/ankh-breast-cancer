"""Check that a fresh checkout reproduces the saved results of the frozen imaging system.

Runs the imaging-v1.0 system (weights from `python -m vision.download_weights`) on the
four sample mammograms in docs/demo/ and compares every box and malignancy probability
with the saved outputs in docs/demo/results/. Exits 1 on any difference.

    PYTHONPATH=src python scripts/verify_demo_results.py [--models local/models] [--device cpu]

It does not touch the test set and does not retrain anything: it checks that code,
weights and config in this repository give the published per-image outputs.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ["malignant_mass", "malignant_mass_2", "malignant_calc", "benign_mass"]
PROB_TOL = 1e-3   # saved values are rounded to 4 decimals
BOX_TOL = 1.0     # pixels


def compare(saved, fresh):
    """Return a list of differences between two schema 1.0 imaging documents."""
    problems = []
    if saved["summary"]["overall_label"] != fresh["summary"]["overall_label"]:
        problems.append(f"label {saved['summary']['overall_label']} != {fresh['summary']['overall_label']}")
    a, b = saved["lesions"], fresh["lesions"]
    if len(a) != len(b):
        return problems + [f"{len(a)} saved boxes, {len(b)} now"]
    for x, y in zip(a, b):
        dp = abs(x["malignancy_probability"] - y["malignancy_probability"])
        db = max(abs(p - q) for p, q in zip(x["bbox_xyxy"], y["bbox_xyxy"]))
        if dp > PROB_TOL or db > BOX_TOL:
            problems.append(f"box {x['id']}: |dprob| {dp:.4f}, |dbox| {db:.1f} px")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", type=Path, default=ROOT / "local/models")
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args()

    from vision.system import MergedSystem

    release = json.loads((ROOT / "configs/imaging-release.json").read_text())
    threshold = release["pipeline"]["classifier_threshold"]
    system = MergedSystem(a.models / "yolov8s_mass_1536.pt", a.models / "yolov8s_calc_tiles_1024.pt",
                          a.models / "b4_3class.pt", threshold, device=a.device)
    failed = 0
    for name in SAMPLES:
        saved = json.loads((ROOT / f"docs/demo/results/{name}.json").read_text())["imaging"]
        fresh, _ = system.predict(ROOT / f"docs/demo/{name}.jpg")
        problems = compare(saved, fresh)
        s = fresh["summary"]
        status = "MISMATCH" if problems else "ok"
        print(f"{status:8} {name}: {s['overall_label']}, max p={s['max_malignancy_probability']}, boxes={s['num_lesions']}")
        for p in problems:
            print(f"         {p}")
        failed += bool(problems)
    print(f"{len(SAMPLES) - failed}/{len(SAMPLES)} samples match the saved results")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
