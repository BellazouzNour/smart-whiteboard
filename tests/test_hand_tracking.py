import types

import numpy as np
import pytest

pytest.importorskip("mediapipe")  # the module imports MediaPipe at load time

from whiteboard.hand_tracking.hand_tracking import (  # noqa: E402
    NOT_FOUND,
    extract_pointer,
    landmarks_to_pixels,
    result_to_detection,
)


def lm(x, y):
    return types.SimpleNamespace(x=x, y=y)


def fake_result(points, score=0.9):
    handed = [[types.SimpleNamespace(score=score)]] if points else []
    return types.SimpleNamespace(hand_landmarks=[points] if points else [], handedness=handed)


def test_extract_pointer_picks_the_requested_landmark():
    pts = np.arange(42, dtype=float).reshape(21, 2)
    assert extract_pointer(pts, 8) == (16.0, 17.0)
    assert extract_pointer(pts, 0) == (0.0, 1.0)


def test_landmarks_are_converted_from_fractions_to_pixels():
    px = landmarks_to_pixels([lm(0.5, 0.25), lm(1.0, 1.0)], 1280, 720)
    assert np.allclose(px, [[640, 180], [1280, 720]])


def test_no_hand_gives_not_found_and_a_hand_gives_its_pointer():
    assert result_to_detection(fake_result([]), 1280, 720, 8) is NOT_FOUND
    points = [lm(i / 21, 0.5) for i in range(21)]
    det = result_to_detection(fake_result(points, 0.8), 1280, 720, 8)
    assert det.found and det.confidence == pytest.approx(0.8)
    assert det.pointer_px == pytest.approx((8 / 21 * 1280, 360.0))
    assert det.landmarks_px.shape == (21, 2)