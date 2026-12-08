"""The detector time guard stops only after an epoch's last.pt is saved past the budget."""
from types import SimpleNamespace
import train_detector


def test_time_guard_stops_after_budget_and_leaves_marker(tmp_path):
    now = [0.0]
    stops = []
    guard = train_detector.time_guard(1.0, tmp_path / "run", start=0.0,
                                      clock=lambda: now[0], stop=lambda: stops.append(True))
    now[0] = 3599
    guard(SimpleNamespace(epoch=4))
    assert not stops and not (tmp_path / "run" / train_detector.STOP_MARKER).exists()
    now[0] = 3601
    guard(SimpleNamespace(epoch=5))
    assert stops == [True]
    assert "epoch 6" in (tmp_path / "run" / train_detector.STOP_MARKER).read_text()
