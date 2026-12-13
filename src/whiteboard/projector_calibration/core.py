"""Projector calibration (camera -> projector) + closed-loop validation.

Complements whiteboard.calibration (camera -> board, subsystem 03), which it does NOT replace.
Pointer mapping / smoothing stays in whiteboard.mapping (subsystem 04).


Course reference: "Camera model, homography and projective geometry".

Why a homography?  The board is a PLANE.  For points of a plane, the pinhole
equation  p ~ K [R | t] P_w  (course: "complete camera equation") loses its third
world coordinate (Z_w = 0) and becomes a 3x3 matrix H acting on homogeneous 2D points:

    p ~ H q      with  H = K [r1 r2 t]

So camera pixels <-> board coordinates is ONE 3x3 matrix, estimated from point
correspondences (the 4 corners of the board are enough).

Coordinate systems (all 2D):
    camera    : pixels (u, v) of the camera image
    board     : interface pixels, origin = top-left corner of the board,
                x to the right, y downwards, size = BoardSpec
    projector : pixels of the image sent to the projector

Two calibrations, both fully automatic (see auto_calibrator.py for the procedure):
    1. camera -> board     : the 4 corners of the physical board, found in the camera image.
    2. camera -> projector : a chessboard is projected and seen by the camera
                             (course: "why do we use a chessboard?"). It tells where
                             each projector pixel lands, so the interface can be
                             pre-warped to fit the board exactly.

Written by hand (simple, explained in the course): homogeneous coordinates,
perspective division, homography from point pairs (linear system + Hartley
normalization), corner ordering, polygon area / angles, line fitting and line
intersection (sub-pixel board corners), reprojection error, smoothing.
OpenCV kept (reliable, no need to rewrite): Canny, findContours, approxPolyDP,
findChessboardCornersSB, warpPerspective.
"""

from __future__ import annotations

import json
import logging
import os
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from whiteboard.calibration.geometry import (
    apply_homography,
    board_corners,
    order_corners,
)
from whiteboard.calibration.geometry import estimate_homography as _estimate_homography
from whiteboard.common.types import BoardSpec, FloatArray
from whiteboard.common.warp import WarpMap

log = logging.getLogger(__name__)

DEFAULT_CALIBRATION_PATH = "data/calibration/projector.json"
WARP_BACKEND = os.environ.get("WHITEBOARD_WARP", "numpy")  # "numpy" | "opencv"


class CalibrationError(ValueError):
    """The calibration data is degenerate, inconsistent or unusable."""


# =============================================================================
# 1. Homogeneous coordinates and homography  (written by hand)
# =============================================================================
def to_homogeneous(points: FloatArray) -> FloatArray:
    """(N, 2) -> (N, 3): add a 1 as third coordinate (course: homogeneous coordinates)."""
    pts = np.asarray(points, dtype=float).reshape(-1, 2)
    return np.hstack([pts, np.ones((len(pts), 1))])


def estimate_homography(src: FloatArray, dst: FloatArray) -> FloatArray:
    """Homography dst ~ H src (N >= 4 pairs), computed by whiteboard.calibration.geometry.

    ONE implementation for the whole project (DLT + Hartley normalization + SVD). This
    wrapper only turns its ValueError into a CalibrationError, which is what the
    calibration procedure knows how to report.
    """
    try:
        return _estimate_homography(src, dst)
    except ValueError as exc:
        raise CalibrationError(str(exc)) from exc


def homography_is_proper(H: FloatArray, points: FloatArray) -> bool:
    """True if H is finite, invertible and keeps every given point in front of the
    'horizon' (the third homogeneous coordinate has the same sign for all of them).
    A change of sign would mean the mapping folds the plane: it is not a real view."""
    H = np.asarray(H, dtype=float)
    if not np.all(np.isfinite(H)) or abs(np.linalg.det(H)) < 1e-12:
        return False
    w = (to_homogeneous(points) @ H.T)[:, 2]
    return bool(np.all(np.abs(w) > 1e-9) and (np.all(w > 0) or np.all(w < 0)))


def rms_reprojection_error(H: FloatArray, src: FloatArray, dst: FloatArray) -> float:
    """RMS distance (in destination units) between H(src) and dst."""
    diff = apply_homography(H, src) - np.asarray(dst, dtype=float).reshape(-1, 2)
    return float(np.sqrt((diff**2).sum(axis=1).mean()))


# =============================================================================
# 2. Small geometry helpers  (written by hand)
# =============================================================================
def polygon_area(pts: FloatArray) -> float:
    """Area of a polygon (shoelace formula)."""
    x, y = pts[:, 0], pts[:, 1]
    return float(0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def quad_angles_deg(quad: FloatArray) -> FloatArray:
    """The 4 interior angles of a quadrilateral, in degrees."""
    angles = []
    for i in range(4):
        a = quad[i - 1] - quad[i]
        b = quad[(i + 1) % 4] - quad[i]
        cosang = np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12)
        angles.append(np.degrees(np.arccos(np.clip(cosang, -1, 1))))
    return np.array(angles)



# =============================================================================
# 3. Board corners in the camera image (fully automatic, sub-pixel)
# =============================================================================
@dataclass(frozen=True)
class BoardDetectionConfig:
    min_area_ratio: float = 0.10  # board area / image area: lower bound
    max_area_ratio: float = 0.97  # upper bound (rejects "the whole image")
    min_angle_deg: float = 60.0  # a rectangle seen in perspective keeps angles
    max_angle_deg: float = 120.0  # not too far from 90 degrees
    border_margin_px: int = 3  # corners on the image border = board cut off
    blur_ksize: int = 5
    canny_low: int = 40
    canny_high: int = 120
    approx_eps_ratio: float = 0.02  # approxPolyDP tolerance, fraction of the perimeter
    refine: bool = True  # sub-pixel corners by line fitting (see refine_quad)
    refine_band_px: int = 8  # edge pixels within this distance of a side are used
    refine_trim_px: float = 1.5  # outlier rejection when fitting a side


def _quad_is_plausible(
    quad: FloatArray, shape: tuple[int, int], cfg: BoardDetectionConfig
) -> bool:
    """Geometric criteria: area, angles, board fully inside the image."""
    h, w = shape
    if (
        not cfg.min_area_ratio
        <= polygon_area(quad) / float(w * h)
        <= cfg.max_area_ratio
    ):
        return False
    angles = quad_angles_deg(quad)
    if angles.min() < cfg.min_angle_deg or angles.max() > cfg.max_angle_deg:
        return False
    m = cfg.border_margin_px
    return not (
        quad[:, 0].min() < m
        or quad[:, 1].min() < m
        or quad[:, 0].max() > w - 1 - m
        or quad[:, 1].max() > h - 1 - m
    )


def _fit_line(pts: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Total least squares line through points: (a point of the line, unit direction).
    The direction is the first principal axis of the centered points (SVD)."""
    c = pts.mean(axis=0)
    _, _, vt = np.linalg.svd(pts - c, full_matrices=False)
    return c, vt[0]


def refine_quad(
    edges: np.ndarray,
    quad: FloatArray,
    band_px: int = 8,
    trim_px: float = 1.5,
    end_ratio: float = 0.15,
) -> FloatArray | None:
    """Sub-pixel corners of a quadrilateral by fitting one line per side.

    approxPolyDP returns integer contour points, biased by the edge thickness. Here:
      1. for each side, collect the edge pixels within `band_px` of the approximate
         side (ignoring the ends, `end_ratio` of the length, where corners are rounded);
      2. fit a line to them (total least squares), dropping outliers farther than
         `trim_px` and refitting;
      3. each corner is the intersection of two neighbouring lines.
    In homogeneous coordinates (course) the line through 2 points is the cross product
    of the points, and the intersection of 2 lines is the cross product of the lines.

    Returns the refined (4, 2) corners (same order), or None if a side has too few
    edge pixels or the result moved too far from the input.
    """
    ys, xs = np.nonzero(edges)
    if len(xs) == 0:
        return None
    pts = np.stack([xs, ys], axis=1).astype(float)

    lines = []
    for i in range(4):
        a, b = quad[i], quad[(i + 1) % 4]
        side = b - a
        length = np.linalg.norm(side)
        if length < 1.0:
            return None
        u = side / length
        n = np.array([-u[1], u[0]])
        rel = pts - a
        along, across = rel @ u, rel @ n
        keep = (
            (along > end_ratio * length)
            & (along < (1 - end_ratio) * length)
            & (np.abs(across) <= band_px)
        )
        sel = pts[keep]
        if len(sel) < 20:
            return None
        for _ in range(3):  # robust fit: drop outliers, refit
            c, v = _fit_line(sel)
            dist = np.abs((sel - c) @ np.array([-v[1], v[0]]))
            inliers = dist <= trim_px
            if inliers.all() or inliers.sum() < 20:
                break
            sel = sel[inliers]
        c, v = _fit_line(sel)
        p1, p2 = np.array([c[0], c[1], 1.0]), np.array([c[0] + v[0], c[1] + v[1], 1.0])
        lines.append(np.cross(p1, p2))  # line through two points

    out = []
    for i in range(4):
        p = np.cross(lines[i - 1], lines[i])  # corner i = side i-1 meets side i
        if abs(p[2]) < 1e-9:
            return None
        out.append(p[:2] / p[2])
    out = np.array(out)
    if np.linalg.norm(out - quad, axis=1).max() > 3 * band_px:
        return None
    return out


def find_board_quad(
    image_bgr: np.ndarray, cfg: BoardDetectionConfig | None = None
) -> FloatArray | None:
    """Find the board (a bright or framed rectangle) in a camera image.

    gray -> blur -> binary image (Canny edges, or Otsu threshold) -> contours ->
    polygon approximation -> keep convex 4-sided shapes that pass the geometric
    criteria -> keep the largest -> order the corners -> refine to sub-pixel.
    Returns a (4, 2) array [TL, TR, BR, BL] in camera pixels, or None.
    """
    cfg = cfg or BoardDetectionConfig()
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (cfg.blur_ksize, cfg.blur_ksize), 0)

    edges_raw = cv2.Canny(gray, cfg.canny_low, cfg.canny_high)
    edges = cv2.dilate(
        edges_raw, np.ones((3, 3), np.uint8), iterations=2
    )  # close small gaps
    _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    best, best_area = None, 0.0
    for binary in (edges, otsu, cv2.bitwise_not(otsu)):
        contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for c in contours:
            approx = cv2.approxPolyDP(
                c, cfg.approx_eps_ratio * cv2.arcLength(c, True), True
            )
            if len(approx) != 4 or not cv2.isContourConvex(approx):
                continue
            quad = order_corners(approx.reshape(4, 2))
            if quad is None or not _quad_is_plausible(quad, gray.shape, cfg):
                continue
            area = polygon_area(quad)
            if area > best_area:
                best, best_area = quad, area

    if best is not None and cfg.refine:
        refined = refine_quad(edges_raw, best, cfg.refine_band_px, cfg.refine_trim_px)
        if refined is not None and _quad_is_plausible(refined, gray.shape, cfg):
            best = refined
    return best


class StableQuad:
    """Temporal stabilization: accept a detection only when the last N frames agree.

    Works for any (K, 2) set of points (the 4 board corners, or the 54 chessboard
    corners). Returns the per-point median of the last N detections once every
    detection is within `max_dev_px` of that median. A missing detection resets the
    buffer.
    """

    def __init__(self, n_frames: int = 15, max_dev_px: float = 3.0) -> None:
        self.n_frames, self.max_dev_px = n_frames, max_dev_px
        self._buf: deque[FloatArray] = deque(maxlen=n_frames)

    def reset(self) -> None:
        self._buf.clear()

    def push(self, quad: FloatArray | None) -> FloatArray | None:
        if quad is None:
            self._buf.clear()
            return None
        self._buf.append(np.asarray(quad, dtype=float))
        if len(self._buf) < self.n_frames:
            return None
        stack = np.stack(self._buf)  # (N, K, 2)
        median = np.median(stack, axis=0)  # (K, 2)
        if np.linalg.norm(stack - median, axis=2).max() > self.max_dev_px:
            self._buf.popleft()  # slide the window, keep trying
            return None
        return median


# =============================================================================
# 4. Projector calibration with a projected chessboard
# =============================================================================
@dataclass(frozen=True)
class PatternSpec:
    """Inner corners of the chessboard. One odd and one even number => no
    180-degree ambiguity."""

    cols: int = 9
    rows: int = 6
    margin_ratio: float = 0.06  # white margin around the pattern (needed for detection)


def _pattern_geometry(
    proj_size: tuple[int, int], spec: PatternSpec
) -> tuple[int, int, int]:
    """(square size s, x0, y0) of the chessboard centred in the projector image."""
    W, H = proj_size
    nx, ny = spec.cols + 1, spec.rows + 1  # number of squares
    s = int(
        min(W * (1 - 2 * spec.margin_ratio) / nx, H * (1 - 2 * spec.margin_ratio) / ny)
    )
    return s, (W - nx * s) // 2, (H - ny * s) // 2


def make_chessboard_pattern(
    proj_size: tuple[int, int], spec: PatternSpec | None = None
) -> tuple[np.ndarray, FloatArray]:
    """Chessboard image to send to the projector + its inner corners (projector pixels).

    The corners are known exactly: they are the "known geometric positions" of the
    course. Returns (BGR image, (cols*rows, 2) corners, row by row).
    Square (i, j) (column i, row j) is black when (i + j) is even, so the top-left
    square is black and the bottom-right one is white: this is what lets us tell the
    pattern from its 180-degree rotation (see order_pattern_corners).
    """
    spec = spec or PatternSpec()
    W, H = proj_size
    nx, ny = spec.cols + 1, spec.rows + 1
    s, x0, y0 = _pattern_geometry(proj_size, spec)

    img = np.full((H, W), 255, np.uint8)
    for j in range(ny):
        for i in range(nx):
            if (i + j) % 2 == 0:
                img[y0 + j * s : y0 + (j + 1) * s, x0 + i * s : x0 + (i + 1) * s] = 0
    corners = np.array(
        [
            [x0 + (i + 1) * s, y0 + (j + 1) * s]
            for j in range(spec.rows)
            for i in range(spec.cols)
        ],
        dtype=float,
    )
    return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), corners


def find_pattern_corners(
    image_bgr: np.ndarray, spec: PatternSpec | None = None
) -> FloatArray | None:
    """Detect the projected chessboard in a camera image. (cols*rows, 2) or None."""
    spec = spec or PatternSpec()
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    size = (spec.cols, spec.rows)
    ok, corners = cv2.findChessboardCornersSB(
        gray, size, flags=cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_ACCURACY
    )
    if not ok:  # older detector as a second chance
        ok, corners = cv2.findChessboardCorners(
            gray,
            size,
            flags=cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE,
        )
        if ok:
            corners = cv2.cornerSubPix(
                gray,
                corners,
                (7, 7),
                (-1, -1),
                (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.01),
            )
    return corners.reshape(-1, 2).astype(float) if ok else None


def pattern_difference_image(shown: np.ndarray, inverted: np.ndarray) -> np.ndarray:
    """Ambient-light-free image of the projected pattern (BGR uint8).

    `shown` and `inverted` are camera images (float gray) of the pattern and of its
    inverse. Room light, wall colour and board albedo add the SAME amount to both, so
    shown - inverted keeps only the projected light: + on the white squares, - on the
    black ones, 0 outside the projection. It is rescaled to 0..255 (0 -> 128).
    """
    diff = np.asarray(shown, dtype=np.float32) - np.asarray(inverted, dtype=np.float32)
    scale = max(float(np.percentile(np.abs(diff), 99.5)), 1.0)
    gray = np.clip(128.0 + diff * (127.0 / scale), 0, 255).astype(np.uint8)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def order_pattern_corners(
    detected: FloatArray,
    known: FloatArray,
    diff_image_bgr: np.ndarray,
    proj_size: tuple[int, int],
    spec: PatternSpec | None = None,
) -> FloatArray:
    """Put the detected chessboard corners in the same order as the known ones.

    The detector may list the corners in reverse order (a 180-degree rotation of the
    grid). The geometry cannot tell: the 54 corners form a point set that maps onto
    itself under a 180-degree rotation, so BOTH orders give a homography with zero
    error (one of them being rotated by 180 degrees: the interface would be projected
    upside down). Only the COLOURS of the squares are not symmetric:
    top-left square black, its right neighbour white.

    For each candidate order we build the exact-fit homography, send the centres of
    these two squares into the camera and read the difference image (white square =
    bright). The right order has "black square darker than white square".
    Raises CalibrationError if the two orders cannot be told apart.
    """
    spec = spec or PatternSpec()
    s, _, _ = _pattern_geometry(proj_size, spec)
    gray = cv2.cvtColor(diff_image_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    black_c = known[0] + np.array(
        [-0.5 * s, -0.5 * s]
    )  # centre of square (0, 0): black
    white_c = known[0] + np.array(
        [+0.5 * s, -0.5 * s]
    )  # centre of square (1, 0): white

    def sample(center_cam):
        x, y = float(center_cam[0]), float(center_cam[1])
        if not (4 <= x < gray.shape[1] - 4 and 4 <= y < gray.shape[0] - 4):
            return None
        return float(cv2.getRectSubPix(gray, (7, 7), (x, y)).mean())

    best, best_margin = None, 0.0
    for cand in (detected, detected[::-1]):
        try:
            H_proj_to_cam = np.linalg.inv(estimate_homography(cand, known))
        except (CalibrationError, np.linalg.LinAlgError):
            continue
        b, w = (
            sample(apply_homography(H_proj_to_cam, [c])[0]) for c in (black_c, white_c)
        )
        if b is None or w is None:
            continue
        margin = w - b  # > 0 when the order is right
        if margin > best_margin:
            best, best_margin = cand, margin
    if best is None or best_margin < 10.0:
        raise CalibrationError(
            "cannot tell the orientation of the projected chessboard "
            "(black/white squares not distinguishable)"
        )
    return best


# =============================================================================
# 5. Calibration result and checks
# =============================================================================
@dataclass(frozen=True)
class CalibrationResult:
    board_spec: BoardSpec
    camera_size: tuple[int, int]
    projector_size: tuple[int, int]
    board_quad_cam: FloatArray  # (4, 2) TL TR BR BL, camera pixels
    H_cam_to_board: FloatArray  # camera pixel -> board unit
    H_cam_to_proj: FloatArray  # camera pixel -> projector pixel
    proj_reproj_error_px: float  # chessboard fit error, in PROJECTOR pixels
    board_in_projector_px: FloatArray  # (4, 2) board corners, in projector pixels
    projector_covers_board: bool  # all 4 board corners inside the projector image
    metrics: dict[str, float] = field(default_factory=dict)  # validation numbers

    @property
    def H_board_to_cam(self) -> FloatArray:
        H = np.linalg.inv(self.H_cam_to_board)
        return H / H[2, 2]

    @property
    def H_board_to_proj(self) -> FloatArray:
        """Used to pre-warp the interface so it lands exactly on the board."""
        H = self.H_cam_to_proj @ self.H_board_to_cam
        return H / H[2, 2]


def compute_calibration(
    board_quad_cam: FloatArray,
    pattern_cam: FloatArray,
    pattern_proj: FloatArray,
    camera_size: tuple[int, int],
    projector_size: tuple[int, int],
    board_spec: BoardSpec | None = None,
) -> CalibrationResult:
    """Combine the two measurements into one CalibrationResult.

    board_quad_cam : 4 board corners found in the camera image (TL TR BR BL).
    pattern_cam    : chessboard corners seen by the camera, in the SAME order as
                     pattern_proj (use order_pattern_corners first).
    pattern_proj   : the same corners in projector pixels (known).
    Raises CalibrationError if a homography is degenerate.
    """
    spec = board_spec or BoardSpec()
    board_quad_cam = np.asarray(board_quad_cam, dtype=float).reshape(4, 2)

    # camera -> board: 4 corners of the board <-> 4 corners of the board system (by hand)
    H_cam_to_board = estimate_homography(board_quad_cam, board_corners(spec))
    if not homography_is_proper(H_cam_to_board, board_quad_cam):
        raise CalibrationError("camera -> board homography is degenerate")

    # camera -> projector: 54 chessboard corners, least squares (by hand)
    pattern_cam = np.asarray(pattern_cam, dtype=float)
    H_cam_to_proj = estimate_homography(pattern_cam, pattern_proj)
    if not homography_is_proper(H_cam_to_proj, pattern_cam):
        raise CalibrationError("camera -> projector homography is degenerate")
    proj_err = rms_reprojection_error(H_cam_to_proj, pattern_cam, pattern_proj)

    # do the 4 board corners fall inside the projected image?
    board_in_proj = apply_homography(H_cam_to_proj, board_quad_cam)
    pw, ph = projector_size
    tol = 0.5  # half a pixel: a corner exactly on the projector border still counts
    covers = bool(
        np.all(
            (board_in_proj[:, 0] >= -tol)
            & (board_in_proj[:, 0] <= pw - 1 + tol)
            & (board_in_proj[:, 1] >= -tol)
            & (board_in_proj[:, 1] <= ph - 1 + tol)
        )
    )

    return CalibrationResult(
        board_spec=spec,
        camera_size=camera_size,
        projector_size=projector_size,
        board_quad_cam=board_quad_cam,
        H_cam_to_board=H_cam_to_board,
        H_cam_to_proj=H_cam_to_proj,
        proj_reproj_error_px=float(proj_err),
        board_in_projector_px=board_in_proj,
        projector_covers_board=covers,
    )


def validate_mapping(result: CalibrationResult) -> dict[str, float]:
    """Algebraic consistency checks of the camera -> board mapping (no extra hardware).

    corner_error : the 4 camera corners must land on the 4 board corners.
    center_error : a rectangle's center maps to the crossing of the diagonals of its
                   image (a property of projective maps), so the board center mapped
                   back to the camera must be where the 2 diagonals cross.
    roundtrip    : board -> camera -> board must return the same point.

    NOTE: with 4 point pairs these checks are satisfied by construction. They catch
    numerical or coding errors, NOT a wrong detection. The real accuracy test is the
    closed-loop check below (project dots, see them, map them).
    """
    spec = result.board_spec
    corner_err = rms_reprojection_error(
        result.H_cam_to_board, result.board_quad_cam, board_corners(spec)
    )

    q = result.board_quad_cam
    # diagonals TL-BR and TR-BL: solve q0 + t (q2 - q0) = q1 + s (q3 - q1)
    A = np.array([q[2] - q[0], -(q[3] - q[1])]).T
    try:
        t, _ = np.linalg.solve(A, q[1] - q[0])
    except np.linalg.LinAlgError as exc:
        raise CalibrationError(
            "degenerate board quadrilateral (parallel diagonals)"
        ) from exc
    diag_cross = q[0] + t * (q[2] - q[0])
    center_cam = apply_homography(
        result.H_board_to_cam, [[(spec.width - 1) / 2, (spec.height - 1) / 2]]
    )[0]
    center_err = float(np.linalg.norm(diag_cross - center_cam))

    probe = np.array([[100.0, 50.0], [spec.width - 80.0, spec.height - 40.0]])
    back = apply_homography(
        result.H_cam_to_board, apply_homography(result.H_board_to_cam, probe)
    )
    return {
        "corner_error_board_units": corner_err,
        "center_error_cam_px": center_err,
        "roundtrip_error_board_units": float(np.abs(back - probe).max()),
    }


_WARP_CACHE: dict[tuple[int, tuple[int, int]], tuple[CalibrationResult, WarpMap]] = {}


def _cached_warp_map(result: CalibrationResult, src_size: tuple[int, int]) -> WarpMap:
    """The warp tables depend only on the calibration and the interface size: build once, reuse.

    The interface may be bigger or smaller than the board (it is the Qt window, e.g. 1920x1080).
    Instead of resizing it first (a second pass over every pixel), the scaling "interface pixel ->
    board pixel" is folded into the homography, so ONE bilinear pass goes from the interface to the
    projector. Corners map to corners: (0, 0) -> (0, 0) and (sw-1, sh-1) -> (W-1, H-1).
    """
    key = (id(result), src_size)
    hit = _WARP_CACHE.get(key)
    if hit is None or hit[0] is not result:  # `is`: an id can be reused by another object
        if len(_WARP_CACHE) >= 4:
            _WARP_CACHE.clear()
        spec = result.board_spec
        sw, sh = src_size
        scale = np.diag([(spec.width - 1) / max(sw - 1, 1), (spec.height - 1) / max(sh - 1, 1), 1.0])
        warp = WarpMap(result.H_board_to_proj @ scale, src_size, result.projector_size)
        hit = _WARP_CACHE[key] = (result, warp)
    return hit[1]


def warp_for_projector(
    interface_bgr: np.ndarray, result: CalibrationResult, backend: str | None = None
) -> np.ndarray:
    """Pre-warp the interface so that, once projected, it fills the board exactly.

    Everything outside the board stays BLACK (= no light on the wall). The interface can have any
    size: it is stretched to the board (same as the Qt interface, which fills the board).
    backend : "numpy" (our own resampling, default) or "opencv" (cv2.warpPerspective,
              about 3x faster). Default can be changed with the WHITEBOARD_WARP
              environment variable, which is the emergency exit if a PC is too slow.
    """
    backend = backend or WARP_BACKEND
    spec = result.board_spec
    if backend == "opencv":
        if interface_bgr.shape[1] != spec.width or interface_bgr.shape[0] != spec.height:
            interface_bgr = cv2.resize(interface_bgr, (spec.width, spec.height))
        return cv2.warpPerspective(
            interface_bgr,
            result.H_board_to_proj,
            result.projector_size,
            flags=cv2.INTER_LINEAR,
            borderValue=(0, 0, 0),
        )
    if backend != "numpy":
        raise ValueError(f"backend must be 'numpy' or 'opencv', got {backend!r}")
    h, w = interface_bgr.shape[:2]
    return _cached_warp_map(result, (w, h)).apply(interface_bgr)


@dataclass(frozen=True)
class CalibrationLimits:
    """Thresholds above which a calibration is REFUSED (never saved, never used)."""

    max_proj_reproj_px: float = 2.0  # chessboard fit, projector pixels
    require_projector_covers_board: bool = True
    max_center_error_cam_px: float = 1.0  # algebraic checks (should be ~0)
    max_roundtrip_error: float = 0.5
    max_dot_mean_error: float = 6.0  # closed-loop check, board units
    max_dot_error: float = 12.0


def check_projection_quality(
    result: CalibrationResult, limits: CalibrationLimits | None = None
) -> list[str]:
    """Reasons to refuse the projector calibration (empty list = accepted)."""
    lim = limits or CalibrationLimits()
    reasons = []
    if result.proj_reproj_error_px > lim.max_proj_reproj_px:
        reasons.append(
            f"chessboard fit error {result.proj_reproj_error_px:.2f} projector px "
            f"> {lim.max_proj_reproj_px:.2f} (pattern badly detected, projection not planar "
            f"or strongly distorted)"
        )
    if lim.require_projector_covers_board and not result.projector_covers_board:
        reasons.append(
            "the projected image does not cover the whole board "
            "(move the projector back, zoom out or re-aim it)"
        )
    return reasons


def check_validation_metrics(
    metrics: dict[str, float], limits: CalibrationLimits | None = None
) -> list[str]:
    """Reasons to refuse the mapping after validation (empty list = accepted)."""
    lim = limits or CalibrationLimits()
    reasons = []
    if metrics.get("center_error_cam_px", np.inf) > lim.max_center_error_cam_px:
        reasons.append(
            f"diagonal-crossing check failed ({metrics.get('center_error_cam_px')} px)"
        )
    if metrics.get("roundtrip_error_board_units", np.inf) > lim.max_roundtrip_error:
        reasons.append(
            f"round-trip check failed ({metrics.get('roundtrip_error_board_units')} units)"
        )
    mean_e = metrics.get("dots_mean_error_board_units")
    max_e = metrics.get("dots_max_error_board_units")
    if mean_e is None or max_e is None:
        reasons.append("closed-loop validation was not performed")
    else:
        if mean_e > lim.max_dot_mean_error:
            reasons.append(
                f"closed-loop mean error {mean_e:.1f} board units > {lim.max_dot_mean_error:.1f}"
            )
        if max_e > lim.max_dot_error:
            reasons.append(
                f"closed-loop max error {max_e:.1f} board units > {lim.max_dot_error:.1f}"
            )
    return reasons


# ---- closed-loop validation: project dots at known board positions, look at them ----
def make_validation_pattern(
    result: CalibrationResult,
    grid: tuple[int, int] = (3, 3),
    margin: float = 0.15,
    radius_px: float = 14.0,
) -> tuple[np.ndarray, FloatArray]:
    """Projector image with white dots drawn at known BOARD positions.

    Returns (BGR image for the projector, (N, 2) board positions of the dots). The
    dot of board position b is drawn at H_board_to_proj(b), so if the calibration is
    right, the camera sees it where H_board_to_cam(b) says and H_cam_to_board maps it
    back to b.
    """
    spec = result.board_spec
    gx, gy = grid
    xs = np.linspace(margin, 1 - margin, gx) * (spec.width - 1)
    ys = np.linspace(margin, 1 - margin, gy) * (spec.height - 1)
    board_pts = np.array([[x, y] for y in ys for x in xs], dtype=float)
    proj_pts = apply_homography(result.H_board_to_proj, board_pts)

    pw, ph = result.projector_size
    img = np.zeros((ph, pw, 3), np.uint8)
    shift = 4  # sub-pixel drawing: coordinates in 1/16 pixel
    for x, y in proj_pts:
        cv2.circle(
            img,
            (round(x * 16), round(y * 16)),
            round(radius_px * 16),
            (255, 255, 255),
            -1,
            cv2.LINE_AA,
            shift,
        )
    return img, board_pts


def locate_dots(
    diff: np.ndarray,
    expected_cam: FloatArray,
    search_radius: int = 30,
    min_contrast: float = 25.0,
) -> FloatArray | None:
    """Sub-pixel centers of the projected dots in a camera difference image.

    diff         : (dots on) - (dots off), float gray, so only projected light remains.
    expected_cam : where each dot should be (only used to choose the search window).
    Each center is the intensity-weighted centroid of the pixels above half of the
    local peak. Returns (N, 2), or None if one dot is missing/too faint.
    """
    h, w = diff.shape
    r = int(search_radius)
    centers = []
    for ex, ey in expected_cam:
        x0, y0 = round(ex) - r, round(ey) - r
        x1, y1 = x0 + 2 * r + 1, y0 + 2 * r + 1
        if x0 < 0 or y0 < 0 or x1 > w or y1 > h:
            return None
        win = diff[y0:y1, x0:x1]
        peak = float(win.max())
        if peak < min_contrast:
            return None
        weights = np.clip(win - 0.5 * peak, 0.0, None)
        total = float(weights.sum())
        yy, xx = np.mgrid[y0:y1, x0:x1]
        centers.append(
            (float((weights * xx).sum() / total), float((weights * yy).sum() / total))
        )
    return np.array(centers)


def dot_errors(
    result: CalibrationResult, measured_cam: FloatArray, board_pts: FloatArray
) -> FloatArray:
    """Distance (board units) between the board position of each dot and where the
    camera -> board mapping puts the dot seen by the camera."""
    mapped = apply_homography(result.H_cam_to_board, measured_cam)
    return np.linalg.norm(mapped - np.asarray(board_pts, dtype=float), axis=1)


# =============================================================================
# 6. Saving / loading  (data/calibration/calibration.json)
# =============================================================================
def save_calibration(
    result: CalibrationResult, path: str | Path = DEFAULT_CALIBRATION_PATH
) -> None:
    """Write the calibration atomically (a crash never leaves a half-written file)."""
    data = {
        "version": 2,  # 2 = corners at (W-1, H-1)
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "board_spec": [result.board_spec.width, result.board_spec.height],
        "camera_size": list(result.camera_size),
        "projector_size": list(result.projector_size),
        "board_quad_cam": result.board_quad_cam.tolist(),
        "H_cam_to_board": result.H_cam_to_board.tolist(),
        "H_cam_to_proj": result.H_cam_to_proj.tolist(),
        "proj_reproj_error_px": result.proj_reproj_error_px,
        "board_in_projector_px": result.board_in_projector_px.tolist(),
        "projector_covers_board": result.projector_covers_board,
        "metrics": {k: float(v) for k, v in result.metrics.items()},
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def load_calibration(path: str | Path = DEFAULT_CALIBRATION_PATH) -> CalibrationResult:
    """Read a calibration file. FileNotFoundError if absent, CalibrationError if corrupt."""
    text = Path(path).read_text()  # FileNotFoundError propagates on purpose
    try:
        d = json.loads(text)
        if d.get("version") != 2:
            raise ValueError("old file format (version != 2): calibrate again")
        result = CalibrationResult(
            board_spec=BoardSpec(*d["board_spec"]),
            camera_size=tuple(d["camera_size"]),
            projector_size=tuple(d["projector_size"]),
            board_quad_cam=np.array(d["board_quad_cam"], dtype=float).reshape(4, 2),
            H_cam_to_board=np.array(d["H_cam_to_board"], dtype=float).reshape(3, 3),
            H_cam_to_proj=np.array(d["H_cam_to_proj"], dtype=float).reshape(3, 3),
            proj_reproj_error_px=float(d["proj_reproj_error_px"]),
            board_in_projector_px=np.array(
                d["board_in_projector_px"], dtype=float
            ).reshape(4, 2),
            projector_covers_board=bool(d["projector_covers_board"]),
            metrics={k: float(v) for k, v in d.get("metrics", {}).items()},
        )
    except (KeyError, TypeError, ValueError) as exc:  # JSONDecodeError is a ValueError
        raise CalibrationError(f"corrupt calibration file {path}: {exc}") from exc
    for name in ("H_cam_to_board", "H_cam_to_proj"):
        if not homography_is_proper(getattr(result, name), result.board_quad_cam):
            raise CalibrationError(f"{name} in {path} is not a valid homography")
    return result


def check_camera_size(result: CalibrationResult, image_shape: tuple[int, ...]) -> None:
    """The mapping is only valid for the camera resolution used during calibration."""
    h, w = image_shape[:2]
    if (w, h) != tuple(result.camera_size):
        raise CalibrationError(
            f"camera delivers {w}x{h} but the calibration was made at "
            f"{result.camera_size[0]}x{result.camera_size[1]}: calibrate again"
        )
