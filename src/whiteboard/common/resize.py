"""Image resizing and resampling, written with plain NumPy (no cv2.resize).

Pixel-center convention: output pixel ``u`` covers the source position
``(u + 0.5) * src_size / out_size - 0.5`` (so a 1:1 resize returns exactly the same image,
and the borders are not shifted).
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

METHODS = ("nearest", "bilinear")


def check_image(image: NDArray[np.uint8], name: str = "image") -> None:
    """Raise ValueError unless ``image`` is a non-empty (H, W, 3) uint8 array."""
    if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
        raise ValueError(
            f"{name} must be a (H, W, 3) uint8 image, got {image.shape} {image.dtype}"
        )
    if image.shape[0] == 0 or image.shape[1] == 0:
        raise ValueError(f"{name} is empty")


def sample(
    image: NDArray[np.uint8],
    xs: NDArray[np.floating],
    ys: NDArray[np.floating],
    method: str = "bilinear",
) -> NDArray[np.uint8]:
    """Read the image at the source positions ``xs`` (columns) and ``ys`` (rows).

    Returns an array of shape ``(len(ys), len(xs), 3)``. Positions outside the image are
    clamped to its border. This is the one function both ``resize`` and the zoom use.
    """
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}, got {method!r}")
    h, w = image.shape[:2]
    xs = np.clip(np.asarray(xs, dtype=np.float32), 0.0, w - 1.0)
    ys = np.clip(np.asarray(ys, dtype=np.float32), 0.0, h - 1.0)

    if method == "nearest":
        xi = np.floor(xs + 0.5).astype(np.intp)  # round half up
        yi = np.floor(ys + 0.5).astype(np.intp)
        return image[yi[:, None], xi[None, :]]

    # Bilinear: every output value is a weighted mean of the 4 nearest source pixels.
    # Done in two passes (horizontal, then vertical): much cheaper than 4 full gathers.
    x0 = np.floor(xs).astype(np.intp)
    x1 = np.minimum(x0 + 1, w - 1)
    fx = (xs - x0).astype(np.float32)[None, :, None]
    y0 = np.floor(ys).astype(np.intp)
    y1 = np.minimum(y0 + 1, h - 1)
    fy = (ys - y0).astype(np.float32)[:, None, None]

    r0, r1 = int(y0.min()), int(y1.max()) + 1  # only the source rows we actually need
    rows = image[r0:r1]
    horizontal = (
        rows[:, x0, :].astype(np.float32) * (1.0 - fx)
        + rows[:, x1, :].astype(np.float32) * fx
    )
    out = horizontal[y0 - r0] * (1.0 - fy) + horizontal[y1 - r0] * fy
    return np.rint(out).astype(np.uint8)


def resize(
    image: NDArray[np.uint8], size: tuple[int, int], method: str = "bilinear"
) -> NDArray[np.uint8]:
    """Resize ``image`` to ``size = (width, height)`` with our own code.

    ``method`` is ``"nearest"`` (blocky, fast) or ``"bilinear"`` (smooth). Note: bilinear
    does not pre-filter, so shrinking an image by more than about 2x looks slightly harsh.
    """
    check_image(image)
    out_w, out_h = size
    if out_w < 1 or out_h < 1:
        raise ValueError(f"size must be at least 1x1, got {size}")
    h, w = image.shape[:2]
    xs = (np.arange(out_w, dtype=np.float32) + 0.5) * (w / out_w) - 0.5
    ys = (np.arange(out_h, dtype=np.float32) + 0.5) * (h / out_h) - 0.5
    return sample(image, xs, ys, method)
