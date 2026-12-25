import numpy as np
import pytest
from vision.feature_knn import validate_rows, grouped_search, fit_selected, predict_embeddings
from vision.cached_postprocess import retain, aggregate


def test_cross_patient_duplicate_and_split_leakage_rejected():
    a = dict(path='train/benign/a.jpg', label='benign', patient_id='a', sha256='same')
    b = dict(path='val/benign/b.jpg', label='benign', patient_id='b', sha256='same')
    with pytest.raises(ValueError, match='Duplicate'):
        validate_rows(dict(train=[a], val=[b]))
    b.update(sha256='other', patient_id='a')
    with pytest.raises(ValueError, match='Patient leakage'):
        validate_rows(dict(train=[a], val=[b]))


def test_fold_search_matches_sklearn_selected_prediction():
    # Numerical agreement protects the optimized shared-distance grid implementation.
    rng = np.random.default_rng(3)
    x = rng.normal(size=(100, 8))
    y = np.tile([0, 0, 1, 1], 25)
    groups = np.repeat(np.arange(50), 2)
    best, grid, folds = grouped_search(x, y, groups, pca_dimensions=(None,))
    from sklearn.model_selection import StratifiedGroupKFold
    from sklearn.metrics import f1_score

    expected = np.zeros(100)
    for fit, check in StratifiedGroupKFold(5, shuffle=True, random_state=42).split(x, y, groups):
        model = fit_selected(x[fit], y[fit], best)
        expected[check] = predict_embeddings(model, x[check])
    assert best['f1'] == pytest.approx(f1_score(y, expected >= 0.5))
    assert len(grid) == 20 and all(f['patient_overlap'] == 0 for f in folds)


def test_nms_retains_classifier_alignment_and_abstention():
    boxes = [
        dict(bbox_xyxy=[0, 0, 10, 10], detection_confidence=0.9, malignancy_probability=0.1),
        dict(bbox_xyxy=[1, 1, 9, 9], detection_confidence=0.8, malignancy_probability=0.9),
    ]
    selected = retain(boxes, nms=0.5)
    assert selected == boxes[:1] and aggregate(selected) == 0.1
    assert aggregate(retain(boxes, confidence=0.95)) == 0
