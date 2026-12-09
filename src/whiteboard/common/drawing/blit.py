"""Pixel-level compositing helpers, written with plain NumPy slicing.

Everything here works on BGR ``uint8`` images of shape (H, W, 3), the format used by
the whole project. Nothing is delegated to OpenCV.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

Color = tuple[int, int, int]


def _check_image(img: NDArray[np.uint8], name: str) -> None:
    """Raise ValueError unless ``img`` is a (H, W, 3) uint8 array."""
    if img.ndim != 3 or img.shape[2] != 3 or img.dtype != np.uint8:
        raise ValueError(
            f"{name} must be a (H, W, 3) uint8 image, got {img.shape} {img.dtype}"
        )


def clip_box(
    x: int, y: int, w: int, h: int, W: int, H: int
) -> tuple[int, int, int, int] | None:
    """Intersect the box (x, y, w, h) with the image area [0, W) x [0, H).

    Returns (x0, y0, x1, y1) in destination coordinates, or None if nothing is visible.
    """
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return None
    return x0, y0, x1, y1


def blit(
    dst: NDArray[np.uint8],
    src: NDArray[np.uint8],
    x: int,
    y: int,
    alpha: float = 1.0,
) -> None:
    """Paste ``src`` onto ``dst`` with its top-left corner at (x, y).

    The paste is clipped to ``dst`` (``src`` may be partly or fully outside). With
    ``alpha < 1`` the result is a blend: ``out = alpha * src + (1 - alpha) * dst``.
    ``dst`` is modified in place.
    """
    _check_image(dst, "dst")
    _check_image(src, "src")
    alpha = min(max(float(alpha), 0.0), 1.0)
    if alpha == 0.0:
        return
    box = clip_box(x, y, src.shape[1], src.shape[0], dst.shape[1], dst.shape[0])
    if box is None:
        return
    x0, y0, x1, y1 = box
    # The part of src that falls inside dst (shift by the paste position).
    patch = src[y0 - y : y1 - y, x0 - x : x1 - x]
    region = dst[y0:y1, x0:x1]
    if alpha == 1.0:
        region[:] = patch
    else:
        blended = alpha * patch.astype(np.float32) + (1.0 - alpha) * region.astype(
            np.float32
        )
        region[:] = np.rint(blended).astype(np.uint8)


def fill_rect(
    dst: NDArray[np.uint8],
    x: int,
    y: int,
    w: int,
    h: int,
    color: Color,
    alpha: float = 1.0,
) -> None:
    """Fill the rectangle (x, y, w, h) with a flat color (clipped, optional alpha)."""
    _check_image(dst, "dst")
    if w <= 0 or h <= 0:
        return
    patch = np.empty((h, w, 3), dtype=np.uint8)
    patch[:] = color
    blit(dst, patch, x, y, alpha)


def draw_rect_outline(
    dst: NDArray[np.uint8],
    x: int,
    y: int,
    w: int,
    h: int,
    color: Color,
    thickness: int = 2,
) -> None:
    """Draw the border of a rectangle as four filled bars of the given thickness."""
    t = max(1, thickness)
    fill_rect(dst, x, y, w, t, color)  # top
    fill_rect(dst, x, y + h - t, w, t, color)  # bottom
    fill_rect(dst, x, y, t, h, color)  # left
    fill_rect(dst, x + w - t, y, t, h, color)  # right
