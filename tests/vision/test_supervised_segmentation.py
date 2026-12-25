import pytest
import torch
from vision.supervised_segmentation import SmallSegmenter, verify_records, overlap_metrics


def test_supervised_output_preserves_odd_crop_coordinates():
    model = SmallSegmenter()
    x = torch.zeros(1, 1, 31, 43)
    assert model(x).shape == x.shape
    y = torch.tensor([[True, False], [False, True]])
    assert overlap_metrics(y, y) == dict(dice=1.0, iou=1.0)


def test_box_masks_and_holdout_rejected_before_pixel_access():
    with pytest.raises(ValueError, match='genuine'):
        verify_records([dict(split='train', mask_source='bbox')])
    with pytest.raises(ValueError, match='development'):
        verify_records([dict(split='test', mask_source='expert_roi')])
