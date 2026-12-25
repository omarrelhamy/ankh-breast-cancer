import math

import pytest

torch = pytest.importorskip("torch")
from losses import BinaryFocalLoss  # noqa: E402


def test_gamma_zero_matches_bce():
    logits = torch.tensor([2.0, -1.0, 0.3])
    y = torch.tensor([1, 0, 1])
    fl = BinaryFocalLoss(gamma=0.0, alpha=0.5)(logits, y)
    bce = torch.nn.functional.binary_cross_entropy_with_logits(logits, y.float())
    assert math.isclose(fl.item(), 0.5 * bce.item(), rel_tol=1e-5)


def test_easy_examples_are_downweighted():
    logits = torch.tensor([6.0])
    y = torch.tensor([1])  # confidently correct
    assert BinaryFocalLoss(gamma=2.0)(logits, y) < 0.01 * BinaryFocalLoss(gamma=0.0)(logits, y)
