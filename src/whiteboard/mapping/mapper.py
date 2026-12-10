"""Coordinate conversion between camera image and rendered board."""

from __future__ import annotations

import numpy as np

from whiteboard.calibration.calibration import CalibrationResult
from whiteboard.calibration.geometry import apply_homography
from whiteboard.common.types import BoardSpec, Point


class BoardMapper:
    """Map coordinates without importing or depending on the Hand Tracking package."""

    def __init__(self, calibration: CalibrationResult) -> None:
        self.calibration = calibration
        self.board: BoardSpec = calibration.board
        self._inverse = np.linalg.inv(
            np.asarray(calibration.homography, dtype=np.float64)
        )

    def image_to_board(self, image_xy: Point) -> Point | None:
        """Return board coordinates, or None for invalid homogeneous projection."""
        try:
            p = apply_homography(
                self.calibration.homography, np.asarray([image_xy], dtype=float)
            )[0]
        except (ValueError, np.linalg.LinAlgError):
            return None
        return float(p[0]), float(p[1])

    def board_to_image(self, board_xy: Point) -> Point | None:
        try:
            p = apply_homography(self._inverse, np.asarray([board_xy], dtype=float))[0]
        except (ValueError, np.linalg.LinAlgError):
            return None
        return float(p[0]), float(p[1])

    def is_inside(self, board_xy: Point, margin: float = 0.0) -> bool:
        x, y = board_xy
        return (
            -margin <= x <= self.board.width - 1 + margin
            and -margin <= y <= self.board.height - 1 + margin
        )
