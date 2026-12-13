"""Automatic whiteboard quadrilateral detection from a camera frame."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class BoardDetectionConfig:
    min_area_ratio: float = 0.08
    max_area_ratio: float = 0.98
    min_solidity: float = 0.88
    approx_epsilon: float = 0.02
    blur_kernel: int = 5
    canny_low: int = 45
    canny_high: int = 140
    expected_aspect_ratio: float | None = None
    aspect_tolerance: float = 0.65


@dataclass(frozen=True)
class BoardDetection:
    corners: NDArray[np.float64]  # TL, TR, BR, BL in camera pixels
    confidence: float
    area_ratio: float


class BoardNotFoundError(RuntimeError):
    """Raised when no sufficiently credible board quadrilateral is found."""


def order_corners(points: NDArray) -> NDArray[np.float64]:
    """Order four points as TL, TR, BR, BL using their convex hull and polar angle."""
    p = np.asarray(points, dtype=np.float64).reshape(4, 2)
    centre = p.mean(axis=0)
    angles = np.arctan2(p[:, 1] - centre[1], p[:, 0] - centre[0])
    ordered = p[np.argsort(angles)]
    # Rotate so the point with minimum x+y is first (top-left for normal camera views).
    start = int(np.argmin(ordered[:, 0] + ordered[:, 1]))
    ordered = np.roll(ordered, -start, axis=0)
    # Ensure clockwise image order TL,TR,BR,BL.
    a, b = ordered[1] - ordered[0], ordered[2] - ordered[1]
    cross = (
        a[0] * b[1] - a[1] * b[0]
    )  # 2D cross product (np.cross on 2D vectors is removed in NumPy 2)
    if cross < 0:
        ordered = ordered[[0, 3, 2, 1]]
    # Reject crossed/concave ordering.
    if abs(cv2.contourArea(ordered.astype(np.float32))) < 1:
        raise ValueError("Degenerate corners")
    return ordered.astype(np.float64)


def _candidate_score(
    corners: NDArray, area_ratio: float, cfg: BoardDetectionConfig
) -> float:
    edges = np.roll(corners, -1, axis=0) - corners
    lengths = np.linalg.norm(edges, axis=1)
    if np.min(lengths) < 20:
        return -1
    # Penalise extremely non-rectangular candidates while tolerating perspective.
    cosines = []
    for i in range(4):
        a = corners[(i - 1) % 4] - corners[i]
        b = corners[(i + 1) % 4] - corners[i]
        cosines.append(
            abs(float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12)))
        )
    rightness = 1 - float(np.mean(cosines))
    max(lengths[0], lengths[2]) / max(1.0, min(lengths[0], lengths[2]))
    aspect_penalty = 0.0
    if cfg.expected_aspect_ratio:
        measured = (lengths[0] + lengths[2]) / (lengths[1] + lengths[3])
        aspect_penalty = min(
            1.0,
            abs(np.log(max(measured, 1e-6) / cfg.expected_aspect_ratio))
            / max(cfg.aspect_tolerance, 1e-6),
        )
    return area_ratio * (0.5 + 0.5 * rightness) * (1 - 0.5 * aspect_penalty)


def detect_board(
    frame_bgr: NDArray, config: BoardDetectionConfig | None = None
) -> BoardDetection:
    """Find the most plausible large quadrilateral; uncertain detections fail closed."""
    cfg = config or BoardDetectionConfig()
    if frame_bgr is None or frame_bgr.ndim not in (2, 3):
        raise ValueError("Expected a valid image")
    h, w = frame_bgr.shape[:2]
    image_area = float(h * w)
    gray = (
        frame_bgr
        if frame_bgr.ndim == 2
        else cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    )
    k = max(3, cfg.blur_kernel | 1)
    gray = cv2.GaussianBlur(gray, (k, k), 0)
    edges = cv2.Canny(gray, cfg.canny_low, cfg.canny_high)
    close_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, close_kernel, iterations=2)
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    candidates = []
    for contour in contours:
        area = abs(cv2.contourArea(contour))
        ar = area / image_area
        if not cfg.min_area_ratio <= ar <= cfg.max_area_ratio:
            continue
        perimeter = cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, cfg.approx_epsilon * perimeter, True)
        if len(approx) != 4 or not cv2.isContourConvex(approx):
            continue
        hull_area = abs(cv2.contourArea(cv2.convexHull(contour)))
        solidity = area / max(hull_area, 1.0)
        if solidity < cfg.min_solidity:
            continue
        try:
            corners = order_corners(approx.reshape(4, 2))
        except ValueError:
            continue
        score = _candidate_score(corners, ar, cfg)
        if score > 0:
            candidates.append((score, corners, ar))
    if not candidates:
        raise BoardNotFoundError(
            "No reliable board quadrilateral detected. Improve contrast/lighting or click the corners: python demo/calibrate_projector.py --manual-corners."
        )
    candidates.sort(key=lambda x: x[0], reverse=True)
    score, corners, area_ratio = candidates[0]
    if score < cfg.min_area_ratio * 0.55:
        raise BoardNotFoundError(
            "Board candidate confidence is too low; calibration was not accepted"
        )
    confidence = float(np.clip(score / max(cfg.min_area_ratio, 0.1), 0, 1))
    return BoardDetection(corners, confidence, float(area_ratio))
