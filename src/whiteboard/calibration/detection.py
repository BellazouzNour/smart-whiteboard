"""Ordering of clicked board corners (TL, TR, BR, BL).

The automatic board detection lives in ``whiteboard.projector_calibration.core.find_board_quad``:
it is the ONLY detector of the project (one calibration chain).
"""

from __future__ import annotations

import cv2
import numpy as np
from numpy.typing import NDArray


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
