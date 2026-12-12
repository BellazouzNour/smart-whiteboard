"""Interface helpers built on top of the main project's primitives.

From the main project:  draw_line (strokes, shapes, eraser), apply_homography (coordinate mapping).
Only kept here because the main project has no equivalent:  Affine matrices, Bezier smoothing,
ellipse points, BGRA alpha blending (composite) and NumPy access to a QImage.
"""
from __future__ import annotations

import numpy as np

from whiteboard.calibration.geometry import apply_homography
from whiteboard.common.resize import sample


# ============================================================================= geometry
class Affine:
    """Affine transform of the plane stored as a 3x3 matrix M acting on column vectors (x, y, 1).

    ``A @ B`` means "apply B first, then A" (same order as a chain of QTransform calls reading
    right to left).  The y axis points down (screen convention), so a positive angle turns clockwise.
    """

    def __init__(self, m: np.ndarray | None = None) -> None:
        self.m = np.eye(3) if m is None else np.asarray(m, dtype=float)

    @staticmethod
    def translation(dx: float, dy: float) -> "Affine":
        return Affine(np.array([[1, 0, dx], [0, 1, dy], [0, 0, 1]], dtype=float))

    @staticmethod
    def scaling(sx: float, sy: float) -> "Affine":
        return Affine(np.array([[sx, 0, 0], [0, sy, 0], [0, 0, 1]], dtype=float))

    @staticmethod
    def rotation(degrees: float) -> "Affine":
        a = np.radians(degrees)
        c, s = round(float(np.cos(a)), 12) + 0.0, round(float(np.sin(a)), 12) + 0.0  # exact for 90, 180...
        return Affine(np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=float))

    def __matmul__(self, other: "Affine") -> "Affine":
        return Affine(self.m @ other.m)

    def inverse(self) -> "Affine":
        return Affine(np.linalg.inv(self.m))

    def map(self, x: float, y: float) -> tuple[float, float]:
        u, v = apply_homography(self.m, np.array([[x, y]], dtype=float))[0]
        return float(u), float(v)

    def as_tuple(self) -> tuple[float, float, float, float, float, float]:
        """(m11, m12, m21, m22, dx, dy): only used to hand the matrix to Qt for *displaying* the page."""
        m = self.m
        return m[0, 0], m[1, 0], m[0, 1], m[1, 1], m[0, 2], m[1, 2]


# ============================================================================= pixel access
def view_bgra(img) -> np.ndarray:
    """Writable (height, width, 4) uint8 view of a 32-bit QImage, without copying the pixels."""
    ptr = img.bits()
    ptr.setsize(img.sizeInBytes())
    rows = np.frombuffer(ptr, np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)
    return rows[:, :img.width()]


# ============================================================================= resampling (common.resize)
def view_page(page: np.ndarray, rotation: int, k: float, x0: float, y0: float,
              width: int, height: int, method: str = "bilinear"):
    """Visible part of ``page`` rotated by ``rotation``, zoomed by ``k``, its corner at (x0, y0).

    Returns (left, top, pixels) in view coordinates, or None if nothing is visible.
    """
    page = np.rot90(page, -(rotation // 90))  # clockwise quarter turns
    rows, cols = page.shape[:2]
    left, top = max(int(x0), 0), max(int(y0), 0)
    right, bottom = min(int(round(x0 + cols * k)), width), min(int(round(y0 + rows * k)), height)
    if left >= right or top >= bottom:
        return None
    xs = (np.arange(left, right) + 0.5 - x0) / k - 0.5  # view pixel -> page pixel
    ys = (np.arange(top, bottom) + 0.5 - y0) / k - 0.5
    return left, top, np.ascontiguousarray(sample(page, xs, ys, method))


def shrink(img, max_w: int, max_h: int):
    """A 32-bit QImage reduced to fit max_w x max_h with our resize code (never enlarged)."""
    if img.isNull():
        return img
    k = min(max_w / img.width(), max_h / img.height())
    if k >= 1:
        return img
    w, h = max(1, round(img.width() * k)), max(1, round(img.height() * k))
    px = view_bgra(img)
    xs = (np.arange(w) + 0.5) * (px.shape[1] / w) - 0.5
    ys = (np.arange(h) + 0.5) * (px.shape[0] / h) - 0.5
    out = np.ascontiguousarray(sample(px, xs, ys))
    return type(img)(out.data, w, h, 4 * w, img.format()).copy()
