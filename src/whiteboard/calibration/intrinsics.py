"""Camera intrinsic calibration (chessboard) and lens-distortion correction.

Why: a homography (image -> board) is only exact for an IDEAL pinhole camera, where
straight lines stay straight. A real lens bends them (barrel distortion): the board
edges and the hand position are shifted, most of all near the image border. We measure
the lens once with a printed chessboard (K = focal length + optical centre, plus the
distortion coefficients), then straighten every frame BEFORE any detection or mapping.

Predefined OpenCV functions used here (justified in the report):
    cv2.findChessboardCorners + cv2.cornerSubPix : find the corners of the printed pattern
    cv2.calibrateCamera   : Zhang's method, estimates K and the distortion coefficients
    cv2.initUndistortRectifyMap + cv2.remap : precomputed lookup table, fast enough per frame
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from whiteboard.common.types import FloatArray

DEFAULT_INTRINSICS_PATH = "data/calibration/camera.json"
MIN_VIEWS = 10
MAX_RMS_PX = 1.5  # above this the calibration is refused (bad detections, bent pattern)


class IntrinsicsError(ValueError):
    """The intrinsic calibration is impossible, unusable or does not match the camera."""


@dataclass(frozen=True)
class Intrinsics:
    camera_matrix: FloatArray  # K, 3x3: [[fx, 0, cx], [0, fy, cy], [0, 0, 1]]
    dist_coeffs: FloatArray  # (k1, k2, p1, p2, k3)
    image_size: tuple[int, int]  # (width, height) used for the calibration
    rms_px: float  # RMS reprojection error of the pattern corners, in pixels
    views: int = 0


def lens_id(intr: Intrinsics | None) -> str:
    """Fingerprint of a lens correction: "none" without one, else a short hash of K,
    the distortion and the image size. Stored with the board calibration."""
    if intr is None:
        return "none"
    data = [intr.camera_matrix.tolist(), intr.dist_coeffs.tolist(), list(intr.image_size)]
    return hashlib.sha1(json.dumps(data).encode()).hexdigest()[:12]


def find_chessboard(
    gray: NDArray[np.uint8], pattern: tuple[int, int]
) -> FloatArray | None:
    """Inner corners (cols, rows) of a printed chessboard, sub-pixel, or None."""
    ok, corners = cv2.findChessboardCorners(
        gray, pattern, cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE
    )
    if not ok:
        return None
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.01)
    corners = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1), criteria)
    return corners.reshape(-1, 2).astype(np.float64)


def calibrate_intrinsics(
    views: list[FloatArray], pattern: tuple[int, int], image_size: tuple[int, int]
) -> Intrinsics:
    """K and distortion from several views of the chessboard (corner lists).

    The square size does not matter: it only scales the camera POSITION, never K or the
    distortion, so squares are taken as 1 unit.
    Only the radial terms k1, k2 are estimated (tangential terms and k3 fixed to 0): a
    webcam is almost purely radial, and fewer unknowns are far more stable with ~15 views.
    """
    if len(views) < MIN_VIEWS:
        raise IntrinsicsError(f"need at least {MIN_VIEWS} views, got {len(views)}")
    cols, rows = pattern
    grid = np.zeros((rows * cols, 3), np.float32)
    grid[:, :2] = np.mgrid[0:cols, 0:rows].T.reshape(-1, 2)  # (0,0,0), (1,0,0), ...
    object_points = [grid for _ in views]
    image_points = [np.asarray(v, np.float32).reshape(-1, 1, 2) for v in views]
    flags = cv2.CALIB_ZERO_TANGENT_DIST | cv2.CALIB_FIX_K3
    rms, K, dist, _, _ = cv2.calibrateCamera(
        object_points, image_points, image_size, None, None, flags=flags
    )
    if not np.isfinite(rms) or rms > MAX_RMS_PX:
        raise IntrinsicsError(
            f"reprojection error {rms:.2f} px > {MAX_RMS_PX} px: pattern not flat, blurred, "
            f"or too few different poses"
        )
    return Intrinsics(
        np.asarray(K, float), np.asarray(dist, float).reshape(-1), image_size, float(rms), len(views)
    )


class Undistorter:
    """Straightens frames with a lookup table computed ONCE (a per-frame remap is ~2 ms)."""

    def __init__(self, intr: Intrinsics) -> None:
        self.size = tuple(intr.image_size)
        # alpha=0: keep only valid pixels, so no black border; the frame keeps its size.
        new_K, _ = cv2.getOptimalNewCameraMatrix(
            intr.camera_matrix, intr.dist_coeffs, self.size, 0.0
        )
        self._map1, self._map2 = cv2.initUndistortRectifyMap(
            intr.camera_matrix, intr.dist_coeffs, None, new_K, self.size, cv2.CV_16SC2
        )

    def apply(self, image: NDArray[np.uint8]) -> NDArray[np.uint8]:
        h, w = image.shape[:2]
        if (w, h) != self.size:
            raise IntrinsicsError(
                f"camera delivers {w}x{h} but the intrinsics were measured at "
                f"{self.size[0]}x{self.size[1]}: calibrate the camera again"
            )
        return cv2.remap(image, self._map1, self._map2, cv2.INTER_LINEAR)


class UndistortedCamera:
    """Wraps any camera (read() -> frame with .image): every frame comes out straightened."""

    def __init__(self, camera, undistorter: Undistorter) -> None:
        self._camera, self._undistorter = camera, undistorter

    def read(self):
        frame = self._camera.read()
        if frame is None:
            return None
        return replace(frame, image=self._undistorter.apply(frame.image))

    def release(self) -> None:
        self._camera.release()

    def __getattr__(self, name: str):  # actual_size, config... of the real camera
        return getattr(self._camera, name)


def save_intrinsics(intr: Intrinsics, path: str | Path = DEFAULT_INTRINSICS_PATH) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "version": 1,
        "camera_matrix": intr.camera_matrix.tolist(),
        "dist_coeffs": intr.dist_coeffs.tolist(),
        "image_size": list(intr.image_size),
        "rms_px": intr.rms_px,
        "views": intr.views,
    }
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def load_intrinsics(path: str | Path = DEFAULT_INTRINSICS_PATH) -> Intrinsics:
    """FileNotFoundError if absent, IntrinsicsError if corrupt."""
    text = Path(path).read_text()
    try:
        d = json.loads(text)
        K = np.array(d["camera_matrix"], float).reshape(3, 3)
        dist = np.array(d["dist_coeffs"], float).reshape(-1)
        size = (int(d["image_size"][0]), int(d["image_size"][1]))
        if not (np.isfinite(K).all() and np.isfinite(dist).all()):
            raise ValueError("non-finite values")
        return Intrinsics(K, dist, size, float(d["rms_px"]), int(d.get("views", 0)))
    except (KeyError, TypeError, ValueError) as exc:
        raise IntrinsicsError(f"corrupt intrinsics file {path}: {exc}") from exc


def wrap_with_intrinsics(camera, path: str | Path = DEFAULT_INTRINSICS_PATH):
    """Return (camera, intrinsics). Without a file the camera is returned unchanged (None)."""
    try:
        intr = load_intrinsics(path)
    except FileNotFoundError:
        return camera, None
    return UndistortedCamera(camera, Undistorter(intr)), intr