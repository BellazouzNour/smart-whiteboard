"""Disk and ring primitives, computed from the squared distance to the center."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from .blit import Color, clip_box


def _distance_mask(
    frame: NDArray[np.uint8], cx: int, cy: int, r_out: int, r_in: int
) -> tuple[tuple[slice, slice], NDArray[np.bool_]] | None:
    """Boolean mask of pixels with r_in^2 <= dist^2 <= r_out^2, on the clipped bounding box.

    Returns the (rows, cols) slices of ``frame`` and the mask, or None if fully outside.
    """
    size = 2 * r_out + 1
    box = clip_box(cx - r_out, cy - r_out, size, size, frame.shape[1], frame.shape[0])
    if box is None:
        return None
    x0, y0, x1, y1 = box
    yy, xx = np.ogrid[y0:y1, x0:x1]  # row / column coordinates of the box
    d2 = (xx - cx) ** 2 + (yy - cy) ** 2  # squared distance to the center
    mask = (d2 <= r_out * r_out) & (d2 >= r_in * r_in)
    return (slice(y0, y1), slice(x0, x1)), mask


def draw_disk(
    frame: NDArray[np.uint8], cx: int, cy: int, radius: int, color: Color
) -> None:
    """Fill a disk of the given radius (pixels), clipped to the frame."""
    if radius < 0:
        return
    res = _distance_mask(frame, cx, cy, radius, 0)
    if res is not None:
        (rows, cols), mask = res
        frame[rows, cols][mask] = color


def draw_ring(
    frame: NDArray[np.uint8],
    cx: int,
    cy: int,
    radius: int,
    thickness: int,
    color: Color,
) -> None:
    """Draw a circle outline: pixels whose distance is in [radius - thickness, radius]."""
    if radius < 0 or thickness < 1:
        return
    res = _distance_mask(frame, cx, cy, radius, max(radius - thickness, 0))
    if res is not None:
        (rows, cols), mask = res
        frame[rows, cols][mask] = color
