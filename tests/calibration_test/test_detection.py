"""Board detection on a synthetic camera image (no camera needed)."""

import cv2
import numpy as np
import pytest

from whiteboard.calibration import BoardNotFoundError, CalibrationSession, detect_board
from whiteboard.common.types import BoardSpec

QUAD = np.array(
    [[210, 120], [1040, 95], [1075, 610], [185, 640]], np.float32
)  # TL TR BR BL


def board_image() -> np.ndarray:
    img = np.full((720, 1280, 3), (120, 125, 130), np.uint8)  # grey wall
    cv2.fillConvexPoly(img, QUAD.astype(np.int32), (235, 235, 235))  # white board
    cv2.polylines(img, [QUAD.astype(np.int32)], True, (60, 60, 60), 2)  # dark frame
    return img


def test_detect_board_finds_the_four_corners_in_order():
    found = detect_board(board_image())
    assert np.abs(found.corners - QUAD).max() < 6.0  # pixels


def test_detect_board_refuses_an_empty_wall():
    with pytest.raises(BoardNotFoundError):
        detect_board(np.full((720, 1280, 3), 120, np.uint8))


def test_calibration_session_completes_on_a_stable_board():
    session = CalibrationSession(BoardSpec(1280, 720), required_frames=5)
    for _ in range(5):
        session.update(board_image())
    assert session.is_complete
    assert session.compute().board == BoardSpec(1280, 720)
