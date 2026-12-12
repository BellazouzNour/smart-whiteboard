"""Interface helpers built on top of the main project's primitives.

From the main project:  draw_line (strokes, shapes, eraser), apply_homography (coordinate mapping).
Only kept here because the main project has no equivalent:  Affine matrices, Bezier smoothing,
ellipse points, BGRA alpha blending (composite) and NumPy access to a QImage.
"""
from __future__ import annotations

import numpy as np

from whiteboard.calibration.geometry import apply_homography
from whiteboard.common.resize import sample
from whiteboard.drawing.primitives import draw_line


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


# ============================================================================= rasterisation
# Pixels are drawn by the primitives of the main project (whiteboard.drawing), not redefined here.
def _thickness(r: float) -> int:
    """Half width (float) used by the interface -> thickness in pixels used by draw_line."""
    return max(1, int(round(2 * r)))


def _box(a, b, r: float, w: int, h: int):
    """Rectangle (x0, y0, x1, y1) touched by the segment a-b, or None if outside the w x h page."""
    reach = r + 2
    x0, y0 = max(int(min(a[0], b[0]) - reach), 0), max(int(min(a[1], b[1]) - reach), 0)
    x1, y1 = min(int(max(a[0], b[0]) + reach) + 1, w), min(int(max(a[1], b[1]) + reach) + 1, h)
    return (x0, y0, x1, y1) if x0 < x1 and y0 < y1 else None


class StrokeRaster:
    """Premultiplied BGRA preview of the item being drawn; only the ``dirty`` rectangle is cleared."""

    def __init__(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.img = np.zeros((h, w, 4), np.uint8)
        self.dirty: tuple[int, int, int, int] | None = None
        self.bgra = (0, 0, 0, 255)

    @property
    def mask(self) -> np.ndarray:
        """True where the stroke covers the page."""
        return self.img[..., 3] > 0

    def begin(self, bgr, alpha: float) -> None:
        self.clear()
        self.bgra = tuple(int(c * alpha + 0.5) for c in bgr) + (int(255 * alpha + 0.5),)

    def clear(self) -> None:
        if self.dirty:
            x0, y0, x1, y1 = self.dirty
            self.img[y0:y1, x0:x1] = 0
            self.dirty = None

    def segment(self, a, b, r: float) -> None:
        box = _box(a, b, r, self.w, self.h)
        if box is None:
            return
        draw_line(self.img, a, b, self.bgra, _thickness(r))
        d = self.dirty
        self.dirty = box if d is None else (min(d[0], box[0]), min(d[1], box[1]),
                                            max(d[2], box[2]), max(d[3], box[3]))

    def polyline(self, pts, r: float) -> None:
        """A stroke through several points; a single point gives a disk."""
        if len(pts) == 1:
            self.segment(pts[0], pts[0], r)
        for a, b in zip(pts[:-1], pts[1:]):
            self.segment(a, b, r)


def smooth_polyline(pts) -> list[tuple[float, float]]:
    """Quadratic Bezier through the mid-points: B(t) = (1-t)^2 P0 + 2(1-t)t C + t^2 P2.

    P0 = the previous mid-point, C = the recorded point, P2 = the next mid-point. This is the
    classic way to turn a jittery list of pointer positions into a smooth curve.
    """
    pts = [(float(x), float(y)) for x, y in pts]
    if len(pts) < 3:
        return pts
    out = [pts[0]]
    cur = np.array(pts[0])
    for a, b in zip(pts[1:-1], pts[2:]):
        c, end = np.array(a), (np.array(a) + np.array(b)) / 2
        n = max(2, int(np.hypot(*(end - cur)) / 2))
        u = np.linspace(0, 1, n + 1)[1:, None]
        out.extend(map(tuple, ((1 - u) ** 2 * cur + 2 * (1 - u) * u * c + u * u * end).tolist()))
        cur = end
    out.append(pts[-1])
    return out


def ellipse_points(cx: float, cy: float, rx: float, ry: float) -> list[tuple[float, float]]:
    """Closed polyline (x, y) = (cx + rx cos t, cy + ry sin t), dense enough to look round."""
    n = max(24, int(np.pi * (rx + ry) / 3))
    t = np.linspace(0, 2 * np.pi, n + 1)
    return list(zip((cx + rx * np.cos(t)).tolist(), (cy + ry * np.sin(t)).tolist()))


# ============================================================================= blending
def composite(ink: np.ndarray, mask: np.ndarray, box, bgr, alpha: float) -> None:
    """Source-over blending in premultiplied alpha:  out = src + dst.(1 - a)  with a = mask.alpha."""
    x0, y0, x1, y1 = box
    a = (mask[y0:y1, x0:x1] * alpha)[..., None]
    dst = ink[y0:y1, x0:x1].astype(np.float32)
    src = np.concatenate([np.asarray(bgr, np.float32) * a, 255.0 * a], axis=2)
    ink[y0:y1, x0:x1] = np.clip(src + dst * (1.0 - a) + 0.5, 0, 255).astype(np.uint8)


def erase_segment(ink: np.ndarray, a, b, r: float) -> None:
    """Eraser: draw a transparent line with the main project's draw_line."""
    draw_line(ink, a, b, (0, 0, 0, 0), _thickness(r))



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
