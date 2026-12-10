"""Automatic board calibration and homography utilities."""
from .geometry import estimate_homography, apply_homography, reprojection_error, board_corners
from .detection import BoardDetection, BoardDetectionConfig, BoardNotFoundError, detect_board
from .calibration import CalibrationResult, CalibrationSession, build_calibration, save_calibration, load_calibration
__all__=["estimate_homography","apply_homography","reprojection_error","board_corners","BoardDetection","BoardDetectionConfig","BoardNotFoundError","detect_board","CalibrationResult","CalibrationSession","build_calibration","save_calibration","load_calibration"]

