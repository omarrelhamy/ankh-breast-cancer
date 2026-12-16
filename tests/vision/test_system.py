import numpy as np

from vision.system import merge_split


def test_merge_split_keeps_masses_from_one_and_calcs_from_other():
    mass = (np.array([[0, 0, 10, 10], [50, 50, 60, 60]], float), np.array([0.9, 0.4]), np.array([0, 1]))
    calc = (np.array([[1, 1, 10, 10], [80, 80, 90, 90], [20, 20, 30, 30]], float),
            np.array([0.95, 0.5, 0.3]), np.array([1, 1, 0]))
    xyxy, conf, cls = merge_split(mass, calc, 0.5)
    # mass-detector calc (0.4) and tile-detector mass (0.3) are dropped; overlapping pair -> NMS keeps 0.95
    assert conf.tolist() == [0.95, 0.5]
    assert cls.tolist() == [1, 1]
    assert xyxy[1].tolist() == [80, 80, 90, 90]


def test_merge_split_empty():
    empty = (np.zeros((0, 4)), np.zeros(0), np.zeros(0, int))
    xyxy, conf, cls = merge_split(empty, empty)
    assert len(conf) == 0 and xyxy.shape == (0, 4)


def test_outline_added_to_details_without_touching_the_result(tmp_path):
    import cv2
    import torch
    from vision.system import FROZEN, MergedSystem

    path = tmp_path / "scan.png"
    cv2.imwrite(str(path), np.full((300, 200), 90, np.uint8))
    boxes = (np.array([[10, 20, 60, 80]], float), np.array([0.5]), np.array([0]))

    class Outliner:
        def outline(self, enh, box):
            assert enh.shape == (300, 200)
            return [[10.0, 20.0], [60.0, 20.0], [35.0, 80.0]]

    def build(segmenter):
        s = object.__new__(MergedSystem)
        s.settings, s.device, s.outputs, s.threshold = dict(FROZEN), torch.device("cpu"), 3, 0.1976
        s.mass = s.calc = None
        s._detect = lambda model, image, imgsz: boxes
        s.classifier = lambda x: torch.tensor([[0.0, 1.0, 0.0]])
        s.tf = lambda crop: torch.zeros(3, 8, 8)
        s.segmenter = segmenter
        return s

    plain, with_outline = [], []
    r0, _ = build(None).predict(path, plain)
    r1, _ = build(Outliner()).predict(path, with_outline)
    assert r0 == r1  # boxes, probabilities and decision unchanged
    assert "outline" not in plain[0]
    assert with_outline[0]["outline"][2] == [35.0, 80.0]
    calc_boxes = (boxes[0], boxes[1], np.array([1]))
    s = build(Outliner())
    s._detect = lambda model, image, imgsz: calc_boxes
    calc_details = []
    s.predict(path, calc_details)
    assert calc_details and "outline" not in calc_details[0]  # masses only
