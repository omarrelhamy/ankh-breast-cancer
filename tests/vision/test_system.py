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
