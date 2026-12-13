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
from .intrinsics import (
    DEFAULT_INTRINSICS_PATH,
    Intrinsics,
    IntrinsicsError,
    Undistorter,
    UndistortedCamera,
    calibrate_intrinsics,
    find_chessboard,
    load_intrinsics,
    save_intrinsics,
    wrap_with_intrinsics,
    lens_id,
)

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
    "DEFAULT_INTRINSICS_PATH",
    "Intrinsics",
    "IntrinsicsError",
    "Undistorter",
    "UndistortedCamera",
    "calibrate_intrinsics",
    "find_chessboard",
    "load_intrinsics",
    "save_intrinsics",
    "wrap_with_intrinsics",
    "lens_id",
]
