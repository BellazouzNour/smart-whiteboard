"""Projector calibration: automatic camera -> projector mapping with closed-loop validation."""

from .auto_calibrator import (
    AutoCalibrationConfig,
    AutoCalibrationOutcome,
    AutoCalibrator,
    CalibrationStep,
)
from .core import (
    DEFAULT_CALIBRATION_PATH,
    CalibrationError,
    CalibrationLimits,
    CalibrationResult,
    PatternSpec,
    check_camera_size,
    check_projection_quality,
    check_validation_metrics,
    load_calibration,
    save_calibration,
    warp_for_projector,
)
from .projector_display import ProjectorDisplay, ProjectorWindow

# Names are prefixed on purpose: whiteboard.calibration already exports a CalibrationResult
# and load/save_calibration for the camera -> board calibration.
ProjectorCalibrationResult = CalibrationResult
save_projector_calibration = save_calibration
load_projector_calibration = load_calibration

__all__ = [
    "DEFAULT_CALIBRATION_PATH",
    "AutoCalibrationConfig",
    "AutoCalibrationOutcome",
    "AutoCalibrator",
    "CalibrationError",
    "CalibrationLimits",
    "CalibrationResult",
    "CalibrationStep",
    "PatternSpec",
    "ProjectorCalibrationResult",
    "ProjectorDisplay",
    "ProjectorWindow",
    "check_camera_size",
    "check_projection_quality",
    "check_validation_metrics",
    "load_projector_calibration",
    "save_projector_calibration",
    "warp_for_projector",
]
