import numpy as np
import pandas as pd
import cv2

from vision.detector_eval import summarize, validation_cohort, parse_detector


def lesion(uid, kind, label, box, patient="P1"):
    x1, y1, x2, y2 = box
    return dict(
        split="val",
        image_uid=uid,
        patient_id=patient,
        label=label,
        abnormality_type=kind,
        x1=x1,
        y1=y1,
        x2=x2,
        y2=y2,
        W=100,
        H=100,
    )


def test_identical_images_are_merged(tmp_path):
    for uid, value in (("a", 7), ("b", 7), ("c", 9)):
        (tmp_path / "jpeg" / uid).mkdir(parents=True)
        cv2.imwrite(str(tmp_path / "jpeg" / uid / "1-1.png"), np.full((100, 100), value, np.uint8))
    rows = [
        lesion("a", "mass", "benign", (10, 10, 30, 30)),
        lesion("b", "calc", "malignant", (50, 50, 60, 60)),
        lesion("c", "mass", "benign", (10, 10, 30, 30), patient="P2"),
        dict(lesion("z", "mass", "benign", (1, 1, 2, 2)), split="train"),
    ]
    pd.DataFrame(rows).to_csv(tmp_path / "m.csv", index=False)
    val, paths, counts = validation_cohort(tmp_path / "m.csv", tmp_path)
    assert counts == {"lesions": 3, "uids": 3, "mammograms": 2}
    assert set(paths) == {"a", "c"}


def test_summarize_rule_and_recall():
    val = pd.DataFrame(
        [
            lesion("a", "mass", "malignant", (10, 10, 30, 30)),
            lesion("a", "calc", "benign", (60, 60, 70, 70)),
            lesion("c", "mass", "benign", (10, 10, 30, 30)),
        ]
    )
    val["mammogram"] = val.image_uid
    boxes = pd.DataFrame(
        [
            dict(
                detector="d",
                mammogram="a",
                rank=1,
                x1=10,
                y1=10,
                x2=30,
                y2=30,
                confidence=0.9,
                box_class=0,
                malignant_probability=0.8,
            ),
            dict(
                detector="d",
                mammogram="a",
                rank=2,
                x1=80,
                y1=80,
                x2=90,
                y2=90,
                confidence=0.5,
                box_class=1,
                malignant_probability=0.1,
            ),
            dict(
                detector="d",
                mammogram="c",
                rank=1,
                x1=40,
                y1=40,
                x2=50,
                y2=50,
                confidence=0.05,
                box_class=0,
                malignant_probability=np.nan,
            ),
        ]
    )
    r = summarize(val, boxes, ["d"], conf=0.10, max_boxes=10, threshold=0.36)["d"]
    assert r["detector"]["mass"] == [1, 2] and r["detector"]["calc"] == [0, 1]
    assert r["detector"]["unmatched_per_image"] == 0.5  # one stray box over two mammograms; low-conf box ignored
    assert r["whole_system"]["tp"] == 1 and r["whole_system"]["tn"] == 1 and r["whole_system"]["f1"] == 1.0


def test_parse_detector():
    assert parse_detector("new=/x/best.pt@1536")[2] == 1536


def test_time_budget_callback(tmp_path):
    from vision.train_detector import time_budget_callback, STOP_MARKER

    now = [0.0]
    stopped = []
    cb = time_budget_callback(1.0, tmp_path / "run", clock=lambda: now[0], stop=lambda: stopped.append(1))
    trainer = type("T", (), {"epoch": 4})()
    now[0] = 1800
    cb(trainer)
    assert not stopped
    now[0] = 3700
    cb(trainer)
    assert stopped and "epoch 5" in (tmp_path / "run" / STOP_MARKER).read_text()


def test_parse_tiled_and_combine():
    from vision.detector_eval import parse_combine

    assert parse_detector("t=/x/best.pt@tile1024")[2:] == (1024, True)
    assert parse_detector("n=/x/best.pt@1536")[3] is False
    assert parse_combine("split=new:0+tiles:1") == ("split", [("new", {0}), ("tiles", {1})])
    assert parse_combine("u=new+tiles")[1] == [("new", None), ("tiles", None)]


def test_combine_boxes_filters_classes_merges_and_reranks():
    from vision.detector_eval import combine_boxes

    def row(det, rank, box, conf, cls):
        x1, y1, x2, y2 = box
        return dict(
            detector=det,
            mammogram="a",
            rank=rank,
            x1=x1,
            y1=y1,
            x2=x2,
            y2=y2,
            confidence=conf,
            box_class=cls,
            malignant_probability=0.5,
        )

    boxes = pd.DataFrame(
        [
            row("new", 1, (0, 0, 10, 10), 0.6, 0),  # mass, kept
            row("new", 2, (50, 50, 60, 60), 0.5, 1),  # calc from new: dropped by class
            row("tiles", 1, (0, 0, 10, 11), 0.9, 0),  # mass from tiles: dropped by class
            row("tiles", 2, (70, 70, 80, 80), 0.7, 1),  # calc, kept
            row("tiles", 3, (70, 70, 80, 81), 0.3, 1),
        ]
    )  # duplicate calc: NMS
    merged = combine_boxes(boxes, "split", [("new", {0}), ("tiles", {1})])
    assert list(merged.confidence) == [0.7, 0.6] and list(merged["rank"]) == [1, 2]
    assert set(merged.detector) == {"split"}
    union = combine_boxes(boxes, "u", [("new", None), ("tiles", None)])
    assert list(union.confidence) == [0.9, 0.7, 0.5]  # overlapping mass boxes merged across detectors
