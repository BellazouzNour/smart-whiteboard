"""Camera -> board calibration: homography, lens correction, persistence."""

from .calibration import (
    CalibrationResult,
    build_calibration,
    load_calibration,
    save_calibration,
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
    "CalibrationResult",
    "apply_homography",
    "board_corners",
    "build_calibration",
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
