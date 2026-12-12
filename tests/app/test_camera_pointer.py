"""Tests for the demo-mode pointer source, with a fake camera and a fake hand detector (no hardware)."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

from whiteboard.app import CameraPointerSource, DemoSetupError
from whiteboard.calibration import build_calibration
from whiteboard.common.types import BoardSpec
from whiteboard.input import RawKeyEvent
from whiteboard.mapping import BoardMapper, PointerTracker

BOARD = BoardSpec(1280, 720)
CORNERS = np.array(
    [[210.0, 120.0], [1040.0, 95.0], [1075.0, 610.0], [185.0, 640.0]]
)  # TL TR BR BL
SIZE = (1280, 720)


@dataclass
class FakeFrame:
    image: np.ndarray
    timestamp: float
    index: int = 0


class FakeCamera:
    def __init__(self, frames: int, size=SIZE) -> None:
        self._remaining = frames
        self._t = 0.0
        self._size = size
        self.released = False

    def read(self):
        if self._remaining == 0:
            return None
        self._remaining -= 1
        self._t += 1 / 30
        return FakeFrame(np.zeros((self._size[1], self._size[0], 3), np.uint8), self._t)

    def release(self) -> None:
        self.released = True


@dataclass
class FakeDetection:
    found: bool
    pointer_px: tuple[float, float] | None
    confidence: float = 0.9


class FakeDetector:
    """Always sees the fingertip where the test says (camera pixels), or no hand."""

    def __init__(self) -> None:
        self.pointer_px: tuple[float, float] | None = None
        self.closed = False

    def track(self, frame_bgr, timestamp):
        return FakeDetection(self.pointer_px is not None, self.pointer_px)

    def close(self) -> None:
        self.closed = True


def make_source(frames=40, camera_size=SIZE):
    calibration = build_calibration(CORNERS, BOARD, SIZE)
    mapper = BoardMapper(calibration)
    camera, detector = FakeCamera(frames, camera_size), FakeDetector()
    tracker = PointerTracker(mapper, BOARD)
    return (
        CameraPointerSource(camera, detector, tracker, SIZE),
        camera,
        detector,
        mapper,
    )


def test_fingertip_is_mapped_to_board_coordinates():
    source, _, detector, mapper = make_source()
    detector.pointer_px = mapper.board_to_image((640.0, 360.0))
    for _ in range(15):
        sample = source.sample()
    assert sample.visible
    assert sample.board_xy == pytest.approx((640.0, 360.0), abs=1.0)


def test_hand_lost_keeps_the_last_position_then_hides_the_pointer():
    source, _, detector, mapper = make_source()
    detector.pointer_px = mapper.board_to_image((300.0, 200.0))
    for _ in range(5):
        seen = source.sample()
    detector.pointer_px = None
    for _ in range(15):  # 0.5 s without hand, longer than the hold time
        lost = source.sample()
    assert not lost.visible
    assert (
        lost.board_xy == seen.board_xy
    )  # the last known position is kept for the clicks


def test_camera_stopping_ends_the_source_without_crash():
    source, _, _, _ = make_source(frames=2)
    source.sample()
    source.sample()
    assert not source.finished
    sample = source.sample()  # no more frames
    assert source.finished and not sample.visible


def test_camera_resolution_different_from_calibration_is_refused():
    source, _, _, _ = make_source(camera_size=(640, 480))
    with pytest.raises(DemoSetupError, match="calibrate again"):
        source.sample()


def test_close_releases_the_camera_and_the_detector():
    source, camera, detector, _ = make_source()
    source.close()
    assert camera.released and detector.closed


class ListInput:
    """Fake remote: the test puts key events in the list, ``poll`` hands them over once."""

    def __init__(self) -> None:
        self.events: list = []

    def poll(self) -> list:
        events, self.events = self.events, []
        return events

    def close(self) -> None:
        pass


