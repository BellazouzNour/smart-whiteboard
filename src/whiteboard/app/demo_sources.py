"""Demo mode wiring: calibration files, camera, hand tracker, remote (subsystem 10).

Everything that needs hardware or heavy libraries (MediaPipe, pynput) is imported inside the
functions, so ``import whiteboard.app`` still works on a machine without them (dev mode, tests).
Every failure becomes a ``DemoSetupError`` whose message tells the user what to do.
"""

from __future__ import annotations

import json
from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray

from whiteboard.calibration import CalibrationResult

from .background_pointer import BackgroundPointerSource
from .camera_pointer import CameraPointerSource
from .config import AppConfig, _resolve
from .pointer import DemoSetupError, PointerSource, _identity

RECALIBRATE = "run: python demo/calibrate_projector.py"
CORNER_TOLERANCE_PX = (
    2.0  # board.json and projector.json must come from the same calibration
)


def _check_lens(config: AppConfig, calibration: CalibrationResult) -> None:
    """The frames of the application must be straightened exactly like the calibration frames."""
    from whiteboard.calibration import IntrinsicsError, lens_id, load_intrinsics

    intr = None
    if config.calibration.intrinsics_file:
        try:
            intr = load_intrinsics(_resolve(config.calibration.intrinsics_file))
        except FileNotFoundError:
            pass  # no lens calibration: the application applies no correction
        except IntrinsicsError as exc:
            raise DemoSetupError(
                f"unusable lens calibration ({exc}): run: python demo/calibrate_camera.py"
            ) from exc
    if calibration.lens != lens_id(intr):
        raise DemoSetupError(
            f"the lens correction changed since the board calibration: {RECALIBRATE}"
        )


def load_demo_calibration(
    config: AppConfig,
) -> tuple[CalibrationResult, Callable[[NDArray[np.uint8]], NDArray[np.uint8]]]:
    """Read and check the calibration files. Returns the camera->board calibration and the pre-warp.

    The pre-warp is what makes the projected interface land exactly on the board: without it the
    pointer (computed in board coordinates) and the picture on the wall would not agree.
    No hardware is used here.
    """
    from whiteboard.calibration import load_calibration

    files = config.calibration
    board_path = _resolve(files.board_file)
    try:
        calibration = load_calibration(board_path)
    except FileNotFoundError as exc:
        raise DemoSetupError(f"no calibration at {board_path}: {RECALIBRATE}") from exc
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise DemoSetupError(
            f"calibration {board_path} is unusable ({exc}): {RECALIBRATE}"
        ) from exc
    if calibration.board != config.board:
        raise DemoSetupError(
            f"the calibration is for a {calibration.board.width}x{calibration.board.height} board "
            f"but the configuration says {config.board.width}x{config.board.height}: {RECALIBRATE}"
        )
    _check_lens(config, calibration)
    if files.projector_file is None:
        return calibration, _identity  # tests on a laptop screen: no pre-warp

    from whiteboard.projector_calibration import (
        CalibrationError,
        check_projection_quality,
        check_validation_metrics,
        load_projector_calibration,
        warp_for_projector,
    )

    projector_path = _resolve(files.projector_file)
    try:
        projector = load_projector_calibration(projector_path)
    except FileNotFoundError as exc:
        raise DemoSetupError(
            f"no projector calibration at {projector_path}: {RECALIBRATE}"
        ) from exc
    except CalibrationError as exc:
        raise DemoSetupError(
            f"projector calibration unusable ({exc}): {RECALIBRATE}"
        ) from exc
    reasons = check_projection_quality(projector) + check_validation_metrics(
        projector.metrics
    )
    if reasons:
        raise DemoSetupError(
            "projector calibration not validated: " + "; ".join(reasons)
        )
    if projector.projector_size != (config.board.width, config.board.height):
        raise DemoSetupError(
            f"the interface is {config.board.width}x{config.board.height} but the projector image "
            f"was calibrated at {projector.projector_size[0]}x{projector.projector_size[1]}: "
            f"{RECALIBRATE} --projector-size {config.board.width}x{config.board.height}"
        )
    moved = np.abs(projector.board_quad_cam - calibration.image_corners).max()
    if moved > CORNER_TOLERANCE_PX:
        raise DemoSetupError(
            "board.json and projector.json do not come from the same calibration "
            f"(board corners differ by {moved:.1f} px): {RECALIBRATE}"
        )
    return calibration, lambda frame: warp_for_projector(frame, projector)


def build_demo_pointer(
    config: AppConfig,
) -> tuple[PointerSource, Callable[[NDArray[np.uint8]], NDArray[np.uint8]]]:
    """Calibration, camera and hand tracker. Returns the pointer source and the output pre-warp."""
    calibration, output = load_demo_calibration(config)

    from whiteboard.camera import CameraConfig, OpenCVCamera
    from whiteboard.hand_tracking import HandTracker
    from whiteboard.hand_tracking.hand_tracking import HandTrackerConfig
    from whiteboard.mapping import BoardMapper, PointerTracker

    try:
        camera_config = CameraConfig(**config.camera)
        hand_config = HandTrackerConfig(**config.hand_tracker)
    except TypeError as exc:
        raise DemoSetupError(
            f"bad 'camera' or 'hand_tracker' section in the configuration: {exc}"
        ) from exc
    if camera_config.mirror:  # the calibration is made on the NON flipped image
        raise DemoSetupError(
            "camera.mirror must be false: the calibration and the mapping use the image as the "
            "camera delivers it (check config/local.yaml)"
        )
    try:
        camera = OpenCVCamera(camera_config)
    except RuntimeError as exc:
        raise DemoSetupError(f"{exc} (is another program using the camera?)") from exc
    try:
        detector = HandTracker(hand_config)
    except FileNotFoundError as exc:
        camera.release()
        raise DemoSetupError(str(exc)) from exc
    if config.calibration.intrinsics_file:  # straighten every frame (lens distortion)
        from whiteboard.calibration import IntrinsicsError, wrap_with_intrinsics

        try:
            camera, _ = wrap_with_intrinsics(
                camera, _resolve(config.calibration.intrinsics_file)
            )
        except IntrinsicsError as exc:
            camera.release()
            detector.close()
            raise DemoSetupError(
                f"unusable lens calibration ({exc}): run: python demo/calibrate_camera.py"
            ) from exc
    tracker = PointerTracker(BoardMapper(calibration), calibration.board, config.tracker)
    camera_pointer = CameraPointerSource(
        camera, detector, tracker, calibration.image_size
    )
    # The camera read and the hand search run in a worker thread: the window must never wait for them.
    return BackgroundPointerSource(camera_pointer), output