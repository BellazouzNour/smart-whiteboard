"""Automatic calibration procedure: board, then projector, then validation.

No manual corner selection and no degraded mode: either the three steps succeed and
the calibration is accepted, or it is refused and the outcome says WHICH step failed
and why. Nothing is saved by this module (the caller saves an accepted result).

    Step 1  BOARD       projector shows black -> find the 4 corners of the physical
                        board, stable over N frames.
    Step 2  PROJECTION  projector shows a chessboard, then its inverse -> the
                        difference image cancels the room light -> detect the corners
                        -> homography camera -> projector. Quality gate.
    Step 3  VALIDATION  projector shows 9 dots placed at known BOARD positions ->
                        the camera finds them -> they are mapped back to the board
                        and compared with where they should be.

Everything is counted in frames (not seconds) so the procedure behaves the same with
a real webcam and with a simulated one.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Protocol

import cv2
import numpy as np

from whiteboard.common.types import BoardSpec

from .core import (
    BoardDetectionConfig,
    CalibrationError,
    CalibrationLimits,
    CalibrationResult,
    PatternSpec,
    StableQuad,
    apply_homography,
    board_corners,
    check_projection_quality,
    check_validation_metrics,
    compute_calibration,
    dot_errors,
    estimate_homography,
    find_board_quad,
    find_pattern_corners,
    homography_is_proper,
    locate_dots,
    make_chessboard_pattern,
    make_validation_pattern,
    order_corners,
    order_pattern_corners,
    pattern_difference_image,
    quad_angles_deg,
    validate_mapping,
)
from .projector_display import ProjectorDisplay

log = logging.getLogger(__name__)


class CameraLike(Protocol):
    """Anything whose read() returns an object with `.image` (BGR), or None."""

    def read(self): ...


class CalibrationStep(Enum):
    BOARD = "step 1 (board detection)"
    PROJECTION = "step 2 (projector calibration)"
    VALIDATION = "step 3 (validation)"


@dataclass(frozen=True)
class AutoCalibrationConfig:
    projector_size: tuple[int, int] = (1280, 720)
    board_spec: BoardSpec = field(default_factory=BoardSpec)
    pattern: PatternSpec = field(default_factory=PatternSpec)
    board: BoardDetectionConfig = field(default_factory=BoardDetectionConfig)
    limits: CalibrationLimits = field(default_factory=CalibrationLimits)

    settle_frames: int = 20  # frames dropped after changing the projected image
    average_frames: int = 8  # frames averaged per capture (noise / flicker)
    stable_frames: int = 15  # board corners must agree on this many frames
    stable_dev_px: float = 3.0
    board_timeout_frames: int = 300  # give up step 1 after this many frames
    min_projection_gain: float = (
        4.0  # mean |pattern - inverse| (gray levels) to say "seen"
    )
    validation_grid: tuple[int, int] = (3, 3)
    dot_radius_px: float = 14.0  # projector pixels
    dot_search_radius: int = 30  # camera pixels
    dot_min_contrast: float = 25.0  # gray levels

    attempts: int = 3  # automatic retries, never an endless loop
    retry_delay_s: float = 3.0

    # Wall mode: no board detection. The "board" is the whole projected image, so the
    # work area is exactly what the projector lights (bare wall, or projector smaller
    # than the physical board).
    wall_mode: bool = False


@dataclass(frozen=True)
class AutoCalibrationOutcome:
    ok: bool
    result: CalibrationResult | None
    failed_step: CalibrationStep | None
    message: str
    attempts: int = 1


class _StepFailed(Exception):
    def __init__(self, step: CalibrationStep, message: str) -> None:
        super().__init__(message)
        self.step, self.message = step, message


Preview = Callable[[np.ndarray, str], None]


class AutoCalibrator:
    def __init__(
        self,
        camera: CameraLike,
        display: ProjectorDisplay,
        config: AutoCalibrationConfig | None = None,
        preview: Preview | None = None,
    ) -> None:
        self.camera, self.display = camera, display
        self.cfg = config or AutoCalibrationConfig()
        self._preview = preview
        self._camera_size: tuple[int, int] | None = None
        pw, ph = self.cfg.projector_size
        self._black = np.zeros((ph, pw, 3), np.uint8)

    # ------------------------------------------------------------------ helpers
    def _read(self, step: CalibrationStep, shown: np.ndarray) -> np.ndarray:
        """Show the current projector image (keeps the window alive) and read a frame."""
        self.display.show(shown)
        frame = self.camera.read()
        if frame is None:
            raise _StepFailed(step, "the camera stopped delivering frames")
        image = frame.image
        self._camera_size = (image.shape[1], image.shape[0])
        return image

    def _notify(
        self, image: np.ndarray, text: str, quad: np.ndarray | None = None
    ) -> None:
        if self._preview is None:
            return
        view = image.copy()
        if quad is not None:
            cv2.polylines(
                view,
                [np.round(quad).astype(np.int32).reshape(-1, 1, 2)],
                True,
                (0, 255, 0),
                2,
            )
        self._preview(view, text)

    def _capture_mean(self, step: CalibrationStep, shown: np.ndarray) -> np.ndarray:
        """Project `shown`, wait for the projector/camera to settle, average some frames."""
        for _ in range(self.cfg.settle_frames):
            self._notify(
                self._read(step, shown),
                f"{step.value}: waiting for the image to settle",
            )
        acc = None
        for _ in range(self.cfg.average_frames):
            bgr = self._read(step, shown)
            self._notify(bgr, f"{step.value}: capturing")
            gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
            acc = gray if acc is None else acc + gray
        return acc / self.cfg.average_frames

    def _check_manual_quad(self, quad: np.ndarray) -> np.ndarray:
        """Accept 4 corners clicked by the user (TL, TR, BR, BL) if they make a real view."""
        step, cfg = CalibrationStep.BOARD, self.cfg
        quad = order_corners(np.asarray(quad, dtype=float).reshape(4, 2))  # TL TR BR BL
        if quad is None:
            raise _StepFailed(step, "the clicked corners are degenerate (aligned or identical)")
        angles = quad_angles_deg(quad)
        if angles.min() < 30.0 or angles.max() > 150.0:
            raise _StepFailed(step, "the clicked corners do not form a plausible board")
        if not homography_is_proper(
            estimate_homography(quad, board_corners(cfg.board_spec)), quad
        ):
            raise _StepFailed(step, "the clicked corners give a degenerate mapping")
        return quad

    def _projection_quad(self, cam_corners: np.ndarray, proj_corners: np.ndarray) -> np.ndarray:
        """Wall mode: where the 4 corners of the PROJECTED IMAGE are in the camera image."""
        step, cfg = CalibrationStep.PROJECTION, self.cfg
        pw, ph = cfg.projector_size
        H_proj_to_cam = np.linalg.inv(estimate_homography(cam_corners, proj_corners))
        frame = np.array([[0, 0], [pw - 1, 0], [pw - 1, ph - 1], [0, ph - 1]], float)
        quad = apply_homography(H_proj_to_cam, frame)
        cw, ch = self._camera_size
        if (
            quad[:, 0].min() < 0
            or quad[:, 1].min() < 0
            or quad[:, 0].max() > cw - 1
            or quad[:, 1].max() > ch - 1
        ):
            raise _StepFailed(
                step,
                "part of the projected image is outside the camera view "
                "(move the camera back or re-aim it)",
            )
        return quad


    # --------------------------------------------------------------------- steps
    def _step_board(self) -> np.ndarray:
        step, cfg = CalibrationStep.BOARD, self.cfg
        for _ in range(cfg.settle_frames):  # let the projector go black
            self._read(step, self._black)

        stable = StableQuad(cfg.stable_frames, cfg.stable_dev_px)
        found = 0
        for _ in range(cfg.board_timeout_frames):
            bgr = self._read(step, self._black)
            quad = find_board_quad(bgr, cfg.board)
            found += quad is not None
            self._notify(bgr, f"{step.value}: looking for the board", quad)
            agreed = stable.push(quad)
            if agreed is not None:
                if not homography_is_proper(
                    estimate_homography(agreed, board_corners(cfg.board_spec)), agreed
                ):
                    raise _StepFailed(
                        step, "the board quadrilateral gives a degenerate mapping"
                    )
                return agreed
        if found == 0:
            raise _StepFailed(
                step,
                "no rectangle looking like a board was found: the whole board must be "
                "visible, well lit, and contrast with the wall (otherwise click the 4 "
                "corners by hand, or use the wall mode)",
            )
        raise _StepFailed(
            step,
            f"a board was seen on {found} frames but its corners never stayed within "
            f"{cfg.stable_dev_px:.1f} px for {cfg.stable_frames} frames "
            f"(camera or board moving, flicker, unstable exposure)",
        )

    def _step_projection(self, quad: np.ndarray | None) -> CalibrationResult:
        step, cfg = CalibrationStep.PROJECTION, self.cfg
        pattern, known = make_chessboard_pattern(cfg.projector_size, cfg.pattern)
        inverse = cv2.bitwise_not(pattern)

        shown = self._capture_mean(step, pattern)
        inverted = self._capture_mean(step, inverse)

        gain = float(np.abs(shown - inverted).mean())
        if gain < cfg.min_projection_gain:
            raise _StepFailed(
                step,
                f"the camera does not see the projected pattern (mean change {gain:.1f} "
                f"gray levels): projector off, wrong screen, or camera not aimed at the "
                f"projection",
            )
        diff_image = pattern_difference_image(shown, inverted)
        self._notify(diff_image, f"{step.value}: pattern difference image")
        corners = find_pattern_corners(diff_image, cfg.pattern)
        if corners is None:
            raise _StepFailed(
                step,
                "the pattern is visible but the chessboard was not detected: the whole "
                "projection must be in the camera view, in focus, without glare",
            )
        try:
            corners = order_pattern_corners(
                corners, known, diff_image, cfg.projector_size, cfg.pattern
            )
            if quad is None:  # wall mode: the board is the projected image itself
                quad = self._projection_quad(corners, known)
            result = compute_calibration(
                quad,
                corners,
                known,
                self._camera_size,
                cfg.projector_size,
                cfg.board_spec,
            )
        except CalibrationError as exc:
            raise _StepFailed(step, str(exc)) from exc
        reasons = check_projection_quality(result, cfg.limits)
        if reasons:
            raise _StepFailed(step, "; ".join(reasons))
        return replace(result, metrics={"projection_gain": gain})

    def _step_validation(self, result: CalibrationResult) -> CalibrationResult:
        step, cfg = CalibrationStep.VALIDATION, self.cfg
        dots, board_pts = make_validation_pattern(
            result, cfg.validation_grid, radius_px=cfg.dot_radius_px
        )
        on = self._capture_mean(step, dots)
        off = self._capture_mean(step, self._black)
        expected = apply_homography(result.H_board_to_cam, board_pts)
        measured = locate_dots(
            on - off, expected, cfg.dot_search_radius, cfg.dot_min_contrast
        )
        if measured is None:
            raise _StepFailed(
                step,
                "the validation dots are not all visible where the calibration predicts "
                "(something moved between step 2 and step 3, or part of the board is "
                "not lit)",
            )
        errors = dot_errors(result, measured, board_pts)
        try:
            metrics = {**result.metrics, **validate_mapping(result)}
        except CalibrationError as exc:
            raise _StepFailed(step, str(exc)) from exc
        metrics["dots_mean_error_board_units"] = float(errors.mean())
        metrics["dots_max_error_board_units"] = float(errors.max())
        reasons = check_validation_metrics(metrics, cfg.limits)
        if reasons:
            raise _StepFailed(step, "; ".join(reasons))
        return replace(result, metrics=metrics)

    # ------------------------------------------------------------------- driving
    def run_once(self, manual_quad: np.ndarray | None = None) -> AutoCalibrationOutcome:
        """One full attempt. Never raises for an expected failure.

        manual_quad : 4 corners clicked by the user (TL, TR, BR, BL, camera pixels). When
                      given, the automatic board detection (step 1) is skipped.
        """
        step = CalibrationStep.BOARD  # step being executed, to report it if a ValueError escapes
        try:
            if self.cfg.wall_mode:
                quad = None  # computed in step 2 from the projected image
            elif manual_quad is not None:
                quad = self._check_manual_quad(manual_quad)
            else:
                quad = self._step_board()
            step = CalibrationStep.PROJECTION
            result = self._step_projection(quad)
            step = CalibrationStep.VALIDATION
            result = self._step_validation(result)
        except _StepFailed as exc:
            log.warning("calibration failed at %s: %s", exc.step.value, exc.message)
            return AutoCalibrationOutcome(False, None, exc.step, exc.message)
        except ValueError as exc:  # numerical problem (point at infinity, degenerate data)
            log.warning("calibration failed at %s: %s", step.value, exc)
            return AutoCalibrationOutcome(False, None, step, f"numerical error: {exc}")
        finally:
            self.display.show(self._black)
        return AutoCalibrationOutcome(True, result, None, "calibration accepted")

    def run(self, manual_quad: np.ndarray | None = None) -> AutoCalibrationOutcome:
        """Up to cfg.attempts automatic attempts, spaced by cfg.retry_delay_s."""
        outcome = None
        for attempt in range(1, self.cfg.attempts + 1):
            log.info("calibration attempt %d/%d", attempt, self.cfg.attempts)
            outcome = replace(self.run_once(manual_quad), attempts=attempt)
            if outcome.ok:
                return outcome
            if attempt < self.cfg.attempts:
                deadline = time.monotonic() + self.cfg.retry_delay_s
                while time.monotonic() < deadline:  # keep the window responsive while waiting
                    self.display.show(self._black)
                    time.sleep(0.05)
        return replace(
            outcome, message=f"{outcome.message} (after {outcome.attempts} attempts)"
        )
