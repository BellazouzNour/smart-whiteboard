from dataclasses import dataclass

from whiteboard.common.types import BoardSpec
from whiteboard.mapping import FilterConfig, PointerTracker


@dataclass
class Detection:
    found: bool
    pointer_px: tuple[float, float] | None
    confidence: float = 0.9


def test_identity_mapping_and_hold_then_hide():
    tracker = PointerTracker(None, BoardSpec(640, 480), FilterConfig(hold_s=0.2))
    a = tracker.update(Detection(True, (100, 120)), 1.0)
    assert a.visible and a.board_xy == (100.0, 120.0)
    b = tracker.update(None, 1.1)
    assert b.visible and b.board_xy == a.board_xy
    c = tracker.update(None, 1.3)
    assert not c.visible and c.board_xy == a.board_xy and c.image_xy is None


def test_far_outside_detection_is_ignored():
    tracker = PointerTracker(None, BoardSpec(640, 480))
    tracker.update(Detection(True, (100, 100)), 1.0)
    out = tracker.update(Detection(True, (900, 900)), 1.03)
    assert out.board_xy == (100.0, 100.0)


def test_reset_clears_previous_pointer():
    tracker = PointerTracker(None, BoardSpec(640, 480))
    tracker.update(Detection(True, (100, 100)), 1.0)
    tracker.reset()
    s = tracker.update(None, 1.1)
    assert s.board_xy is None and not s.visible
