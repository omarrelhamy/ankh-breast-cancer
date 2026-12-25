import json
import numpy as np
import pandas as pd

from vision.decision_rule import rule_scores, pick_threshold, main


def boxes():
    rows = [
        ("a", 1, 0.9, 0.8, 0.1),
        ("a", 2, 0.2, 0.3, 0.6),
        ("b", 1, 0.5, 0.7, 0.25),
        ("b", 2, 0.3, 0.2, 0.05),
        ("c", 1, 0.15, 0.6, 0.35),
    ]
    df = pd.DataFrame(rows, columns=["mammogram", "rank", "confidence", "malignant_probability", "normal_probability"])
    df["detector"] = "d"
    return df


def test_rules():
    r = rule_scores(boxes(), pd.Index(["a", "b", "c", "z"]))
    assert r["max_prob"].tolist() == [0.8, 0.7, 0.6, 0.0]
    assert np.allclose(r["conf_x_prob"].tolist(), [0.72, 0.35, 0.09, 0.0])
    assert r["skip_normal"]["a"] == 0.8  # second box (normal 0.6) ignored either way
    assert r["top3_conf0.25"].tolist() == [0.8, 0.7, 0.0, 0.0]


def test_threshold_respects_recall():
    y = np.array([1, 1, 0, 0])
    s = np.array([0.9, 0.4, 0.5, 0.1])
    t, f1, recall, precision = pick_threshold(y, s, 0.8)
    assert recall >= 0.8 and t == 0.4


def test_main_writes_frozen_rule(tmp_path, monkeypatch):
    boxes().to_csv(tmp_path / "boxes.csv", index=False)
    pd.Series({"a": 1, "b": 1, "c": 0, "z": 0}, name="truth").to_csv(tmp_path / "truth.csv")
    monkeypatch.setattr(
        "sys.argv", ["x", "--eval-dir", str(tmp_path), "--detector", "d", "--out", str(tmp_path / "rule.json")]
    )
    main()
    frozen = json.loads((tmp_path / "rule.json").read_text())
    assert frozen["mammograms"] == 4 and frozen["frozen_rule"]["recall"] >= 0.8


def test_rule_ignores_boxes_outside_the_phase2_filter():
    df = boxes()
    extra = df.iloc[[0]].assign(rank=11, malignant_probability=0.99, confidence=0.95)
    r = rule_scores(pd.concat([df, extra]), pd.Index(["a"]))
    assert r["max_prob"]["a"] == 0.8


def test_bootstrap_interval_contains_point():
    from vision.decision_rule import bootstrap

    y = np.array([1, 0] * 50)
    s = np.linspace(0, 1, 100)
    ci = bootstrap(y, s, 0.5, n=200)
    assert ci["f1_95ci"][0] <= ci["f1_95ci"][1] and ci["resamples"] > 150
