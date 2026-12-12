"""Rounded rectangles (anti-aliased) and vertical gradients, written with plain NumPy.

A rounded rectangle is described by its signed distance field (SDF): for each pixel we
compute how far it is from the shape's edge (negative inside, positive outside), then turn
that distance into a coverage between 0 and 1. A pixel exactly on the edge is half covered,
which gives smooth (anti-aliased) corners at no extra cost.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from numpy.typing import NDArray

from .blit import Color, _check_image, clip_box


@lru_cache(maxsize=128)
def _coverage(
    w: int, h: int, radius: float, shrink: float = 0.0
) -> NDArray[np.float32]:
    """Coverage (0..1) of a ``w x h`` rounded rectangle shrunk by ``shrink`` pixels on each side.

    Cached: the menu draws the same button sizes every frame. The returned array is read-only.
    """
    half_w, half_h = w / 2 - shrink, h / 2 - shrink
    if half_w <= 0 or half_h <= 0:
        empty = np.zeros((h, w), dtype=np.float32)
        empty.setflags(write=False)
        return empty
    r = min(max(radius - shrink, 0.0), half_w, half_h)
    # Pixel centers, relative to the center of the rectangle.
    px = np.abs(np.arange(w, dtype=np.float32) + 0.5 - w / 2)[None, :]
    py = np.abs(np.arange(h, dtype=np.float32) + 0.5 - h / 2)[:, None]
    qx, qy = px - (half_w - r), py - (half_h - r)
    outside = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0))
    inside = np.minimum(np.maximum(qx, qy), 0.0)
    dist = outside + inside - r  # < 0 inside the shape, > 0 outside
    cov = np.clip(0.5 - dist, 0.0, 1.0).astype(np.float32)
    cov.setflags(write=False)  # shared through the cache: nobody may modify it
    return cov


def _composite(
    dst: NDArray[np.uint8],
    x: int,
    y: int,
    cov: NDArray[np.float32],
    color: Color,
    alpha: float,
) -> None:
    """Blend ``color`` onto ``dst`` where ``cov`` (anchored at (x, y)) is not zero."""
    h, w = cov.shape
    box = clip_box(x, y, w, h, dst.shape[1], dst.shape[0])
    if box is None:
        return
    x0, y0, x1, y1 = box
    a = (cov[y0 - y : y1 - y, x0 - x : x1 - x] * alpha)[
        :, :, None
    ]  # (h, w, 1) opacity per pixel
    region = dst[y0:y1, x0:x1]
    blended = (
        region.astype(np.float32) * (1.0 - a) + np.array(color, dtype=np.float32) * a
    )
    region[:] = np.rint(blended).astype(np.uint8)


def draw_rounded_rect(
    dst: NDArray[np.uint8],
    x: int,
    y: int,
    w: int,
    h: int,
    radius: float,
    fill: Color | None = None,
    outline: Color | None = None,
    thickness: int = 2,
    alpha: float = 1.0,
) -> None:
    """Draw a rounded rectangle with an optional fill and an optional outline (clipped).

    ``radius`` is limited to half of the smaller side. ``alpha`` is the opacity of both.
    """
    _check_image(dst, "dst")
    if w <= 0 or h <= 0:
        return
    alpha = min(max(float(alpha), 0.0), 1.0)
    outer = _coverage(w, h, max(radius, 0.0))
    if fill is not None:
        _composite(dst, x, y, outer, fill, alpha)
    if outline is not None and thickness > 0:
        inner = _coverage(w, h, max(radius, 0.0), shrink=float(thickness))
        _composite(dst, x, y, np.clip(outer - inner, 0.0, 1.0), outline, alpha)


def vertical_gradient(
    width: int, height: int, top: Color, bottom: Color
) -> NDArray[np.uint8]:
    """Return a ``(height, width, 3)`` image going smoothly from ``top`` to ``bottom`` color."""
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    t = np.linspace(0.0, 1.0, height, dtype=np.float32)[
        :, None
    ]  # 0 at the top, 1 at the bottom
    column = (1.0 - t) * np.array(top, dtype=np.float32) + t * np.array(
        bottom, dtype=np.float32
    )
    image = np.empty((height, width, 3), dtype=np.uint8)
    image[:] = np.rint(column).astype(np.uint8)[:, None, :]
    return image
