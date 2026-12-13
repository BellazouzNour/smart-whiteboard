"""Board calibration session, validation, and persistence."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.types import BoardSpec, FloatArray

from .detection import BoardDetectionConfig, detect_board
from .geometry import (
    apply_homography,
    board_corners,
    estimate_homography,
)


@dataclass(frozen=True)
class CalibrationResult:
    homography: FloatArray
    image_corners: FloatArray
    board: BoardSpec
    reprojection_error: float
    created_at: str
    image_size: tuple[int, int] | None = None  # width, height
    detection_confidence: float = 1.0
    lens: str = "none"


def _validation_points(corners: NDArray) -> NDArray:
    tl, tr, br, bl = corners
    return np.array(
        [
            tl,
            tr,
            br,
            bl,
            (tl + tr + br + bl) / 4,
            (tl + tr) / 2,
            (tr + br) / 2,
            (br + bl) / 2,
            (bl + tl) / 2,
        ],
        dtype=np.float64,
    )


def _board_validation_points(board: BoardSpec) -> NDArray:
    c = board_corners(board)
    tl, tr, br, bl = c
    return np.array(
        [
            *c,
            (tl + tr + br + bl) / 4,
            (tl + tr) / 2,
            (tr + br) / 2,
            (br + bl) / 2,
            (bl + tl) / 2,
        ],
        dtype=np.float64,
    )


def build_calibration(
    image_corners: FloatArray,
    board: BoardSpec,
    image_size: tuple[int, int] | None = None,
    confidence: float = 1.0,
    lens: str = "none",
) -> CalibrationResult:
    """Create and validate a camera-image to interface-board transform."""
    corners = np.asarray(image_corners, dtype=np.float64)
    if corners.shape != (4, 2) or not np.isfinite(corners).all():
        raise ValueError(
            "image_corners must be finite shape (4,2), ordered TL,TR,BR,BL"
        )
    # Convexity and non-zero area guard against bad corner ordering.
    cross = []
    for i in range(4):
        a = corners[(i + 1) % 4] - corners[i]
        b = corners[(i + 2) % 4] - corners[(i + 1) % 4]
        cross.append(float(a[0] * b[1] - a[1] * b[0]))
    # In image coordinates (x right, y down), TL->TR->BR->BL has positive turns.
    if not all(x > 1e-6 for x in cross):
        raise ValueError(
            "Board corners are degenerate, crossed, or not ordered TL, TR, BR, BL"
        )
    H = estimate_homography(corners, board_corners(board))
    # The four corners define H exactly. Validate numerical stability at nine
    # board locations by projecting them backwards and forwards (not by
    # pretending image-space edge midpoints correspond to board-space midpoints).
    expected = _board_validation_points(board)
    inverse = np.linalg.inv(H)
    image_validation = apply_homography(inverse, expected)
    round_trip = apply_homography(H, image_validation)
    err = float(np.linalg.norm(round_trip - expected, axis=1).mean())
    if not np.isfinite(err) or err > max(board.width, board.height) * 0.02:
        raise ValueError(
            f"Homography validation failed (mean error {err:.2f} board units)"
        )
    return CalibrationResult(
        H,
        corners.copy(),
        board,
        err,
        datetime.now(timezone.utc).isoformat(),
        image_size,
        float(confidence),
        lens,
    )


class CalibrationSession:
    """Collect stable automatic detections and compute one calibration."""

    def __init__(
        self,
        board: BoardSpec,
        required_frames: int = 12,
        config: BoardDetectionConfig | None = None,
    ) -> None:
        if required_frames < 3:
            raise ValueError("required_frames must be at least 3")
        self.board = board
        self.required_frames = required_frames
        self.config = config or BoardDetectionConfig()
        self._detections: list[NDArray[np.float64]] = []
        self._image_size: tuple[int, int] | None = None
        self._confidence = []

    @property
    def progress(self) -> int:
        return len(self._detections)

    @property
    def is_complete(self) -> bool:
        return self.progress >= self.required_frames

    def reset(self) -> None:
        self._detections.clear()
        self._confidence.clear()
        self._image_size = None

    def update(self, frame_bgr: NDArray) -> bool:
        """Add a detected frame if its corners are stable; return completion state."""
        h, w = frame_bgr.shape[:2]
        det = detect_board(frame_bgr, self.config)
        if self._image_size is not None and self._image_size != (w, h):
            self.reset()
        self._image_size = (w, h)
        if self._detections:
            median = np.median(np.stack(self._detections[-5:]), axis=0)
            movement = float(np.mean(np.linalg.norm(det.corners - median, axis=1)))
            if movement > max(w, h) * 0.025:
                self._detections.clear()
                self._confidence.clear()
        self._detections.append(det.corners)
        self._confidence.append(det.confidence)
        if len(self._detections) > self.required_frames:
            self._detections.pop(0)
            self._confidence.pop(0)
        return self.is_complete

    def compute(self) -> CalibrationResult:
        if not self.is_complete:
            raise RuntimeError(
                f"Need {self.required_frames} stable detections; have {self.progress}"
            )
        corners = np.median(np.stack(self._detections), axis=0)
        return build_calibration(
            corners, self.board, self._image_size, float(np.mean(self._confidence))
        )


def save_calibration(result: CalibrationResult, path: str | Path) -> None:
    """Persist calibration as a versioned JSON document."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "homography": result.homography.tolist(),
        "image_corners": result.image_corners.tolist(),
        "board": {"width": result.board.width, "height": result.board.height},
        "reprojection_error": result.reprojection_error,
        "created_at": result.created_at,
        "image_size": result.image_size,
        "detection_confidence": result.detection_confidence,
        "lens": result.lens,
    }
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(target)


def load_calibration(path: str | Path) -> CalibrationResult:
    """Load and structurally validate a previously saved calibration."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("version") != 1:
        raise ValueError("Unsupported calibration file version")
    b = data["board"]
    board = BoardSpec(int(b["width"]), int(b["height"]))
    corners = np.asarray(data["image_corners"], dtype=np.float64)
    H = np.asarray(data["homography"], dtype=np.float64)
    if corners.shape != (4, 2) or H.shape != (3, 3) or not np.isfinite(H).all():
        raise ValueError("Invalid calibration file")
    # Recompute from corners to avoid trusting a corrupted/stale matrix.
    verified = build_calibration(
        corners,
        board,
        tuple(data["image_size"]) if data.get("image_size") else None,
        float(data.get("detection_confidence", 1)),
    )
    if not np.allclose(
        verified.homography / H[2, 2], H / H[2, 2], rtol=1e-4, atol=1e-4
    ):
        raise ValueError("Stored homography does not match stored corners")
    return CalibrationResult(
        H,
        corners,
        board,
        float(data["reprojection_error"]),
        str(data["created_at"]),
        verified.image_size,
        verified.detection_confidence,
        str(data.get("lens", "unknown")),
    )
