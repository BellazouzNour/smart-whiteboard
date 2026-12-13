"""Automatic board calibration and homography utilities."""

from .calibration import (
    CalibrationResult,
    CalibrationSession,
    build_calibration,
    load_calibration,
    save_calibration,
)
from .detection import (
    BoardDetection,
    BoardDetectionConfig,
    BoardNotFoundError,
    detect_board,
)
from .geometry import (
    apply_homography,
    board_corners,
    estimate_homography,
    reprojection_error,
)
from .manual import order_clicked_corners, pick_board_corners

__all__ = [
    "BoardDetection",
    "BoardDetectionConfig",
    "BoardNotFoundError",
    "CalibrationResult",
    "CalibrationSession",
    "apply_homography",
    "board_corners",
    "build_calibration",
    "detect_board",
    "estimate_homography",
    "load_calibration",
    "reprojection_error",
    "save_calibration",
    "order_clicked_corners",
    "pick_board_corners",
]
