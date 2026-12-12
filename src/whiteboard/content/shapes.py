"""Real geometric shapes for the drawing window (subsystem 09): rectangle, ellipse, triangle, line, arrow.

Everything is computed with NumPy, like ``common/drawing``: for each pixel near the shape we compute the
signed distance to its border (negative inside), and the distance becomes an anti-aliased coverage in
[0, 1]. A shape is described by its bounding box ``Rect`` (what the user drags out, like in Paint), so it
can be resized by drawing it again and moved as one object (see ``objects.py``).
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.drawing import Color
from whiteboard.common.types import Point, Rect

SHAPE_KINDS = ("rect", "ellipse", "triangle", "line", "arrow")
ARROW_HEAD_ANGLE = math.radians(28)


def _darker(color: Color, factor: float = 0.6) -> Color:
    return (int(color[0] * factor), int(color[1] * factor), int(color[2] * factor))


def triangle_points(w: float, h: float) -> list[Point]:
    """Isosceles triangle in a box of w x h: apex at the top center, base at the bottom."""
    return [(w / 2, 0.0), (w, h), (0.0, h)]


def line_points(rect: Rect, line_from: tuple[int, int]) -> tuple[Point, Point]:
    """Ends of a line / arrow in board coordinates: from the corner ``line_from`` (0 or 1 for x and y) to the opposite one."""
    fx, fy = line_from
    p1 = (rect.x + fx * rect.w, rect.y + fy * rect.h)
    p2 = (rect.x + (1 - fx) * rect.w, rect.y + (1 - fy) * rect.h)
    return p1, p2


def arrow_segments(p1: Point, p2: Point, width: float) -> list[tuple[Point, Point]]:
    """The shaft and the two sides of the head of an arrow going from p1 to p2."""
    length = max(14.0, 4.0 * width)
    angle = math.atan2(p1[1] - p2[1], p1[0] - p2[0])  # direction from the tip back to the start
    segments = [(p1, p2)]
    for sign in (-1, 1):
        a = angle + sign * ARROW_HEAD_ANGLE
        segments.append((p2, (p2[0] + length * math.cos(a), p2[1] + length * math.sin(a))))
    return segments


def _distance_to_segment(x: NDArray, y: NDArray, a: Point, b: Point) -> NDArray:
    abx, aby = b[0] - a[0], b[1] - a[1]
    denom = abx * abx + aby * aby
    if denom == 0:
        return np.hypot(x - a[0], y - a[1])
    t = np.clip(((x - a[0]) * abx + (y - a[1]) * aby) / denom, 0.0, 1.0)
    return np.hypot(x - (a[0] + t * abx), y - (a[1] + t * aby))


def segment_distance(xy: Point, a: Point, b: Point) -> float:
    """Distance from a point to the segment [a, b] (used to pick a thin line)."""
    return float(_distance_to_segment(np.float64(xy[0]), np.float64(xy[1]), a, b))


def _signed_distance(kind: str, x: NDArray, y: NDArray, w: float, h: float) -> NDArray:
    """Signed distance (pixels, negative inside) to a closed shape in a box of w x h at the origin."""
    if kind == "rect":
        qx, qy = np.abs(x - w / 2) - w / 2, np.abs(y - h / 2) - h / 2
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)
    if kind == "ellipse":
        a, b = w / 2, h / 2
        k = np.hypot((x - a) / a, (y - b) / b)
        return (k - 1.0) * min(a, b)
    if kind == "triangle":
        pts = triangle_points(w, h)
        cx, cy = sum(p[0] for p in pts) / 3, sum(p[1] for p in pts) / 3
        sd = np.full(x.shape, -1e9)
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            ex, ey = x2 - x1, y2 - y1
            norm = math.hypot(ex, ey)
            nx, ny = ey / norm, -ex / norm
            if nx * (cx - x1) + ny * (cy - y1) > 0:  # make the normal point outward
                nx, ny = -nx, -ny
            sd = np.maximum(sd, (x - x1) * nx + (y - y1) * ny)
        return sd
    raise ValueError(f"unknown closed shape {kind!r}")


def triangle_contains(rect: Rect, xy: Point) -> bool:
    """True if the point is inside the triangle drawn in ``rect``."""
    sd = _signed_distance("triangle", np.float64(xy[0] - rect.x), np.float64(xy[1] - rect.y), rect.w, rect.h)
    return bool(sd <= 0)


def ellipse_contains(rect: Rect, xy: Point) -> bool:
    a, b = rect.w / 2, rect.h / 2
    return ((xy[0] - rect.x - a) / a) ** 2 + ((xy[1] - rect.y - b) / b) ** 2 <= 1.0


def _paint(frame: NDArray[np.uint8], x0: int, y0: int, coverage: NDArray, color: Color) -> None:
    """Blend ``color`` into ``frame`` at (x0, y0) with a coverage map (already clipped to the frame)."""
    h, w = coverage.shape
    roi = frame[y0 : y0 + h, x0 : x0 + w]
    alpha = coverage[..., None]
    roi[:] = (roi * (1.0 - alpha) + np.asarray(color, dtype=np.float64) * alpha).astype(np.uint8)


def draw_shape(
    frame: NDArray[np.uint8],
    kind: str,
    rect: Rect,
    color: Color,
    width: int = 4,
    filled: bool = False,
    line_from: tuple[int, int] = (0, 0),
) -> None:
    """Draw a shape inside the box ``rect`` on ``frame`` (in place, clipped, anti-aliased).

    ``width`` is the thickness of the border / of the line; ``filled`` fills closed shapes with ``color``
    (with a darker border). ``line_from`` tells which corner a line or an arrow starts from.
    """
    if kind not in SHAPE_KINDS:
        raise ValueError(f"unknown shape {kind!r}, expected one of {SHAPE_KINDS}")
    fh, fw = frame.shape[:2]
    pad = int(max(width, 14)) + 3  # room for the thick lines and the head of an arrow
    x0, y0 = max(0, rect.x - pad), max(0, rect.y - pad)
    x1, y1 = min(fw, rect.x + rect.w + pad), min(fh, rect.y + rect.h + pad)
    if x1 <= x0 or y1 <= y0:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1]
    x, y = xs + 0.5, ys + 0.5  # pixel centers, board coordinates
    if kind in ("line", "arrow"):
        p1, p2 = line_points(rect, line_from)
        segments = [(p1, p2)] if kind == "line" else arrow_segments(p1, p2, width)
        dist = np.full(x.shape, 1e9)
        for a, b in segments:
            dist = np.minimum(dist, _distance_to_segment(x, y, a, b))
        _paint(frame, x0, y0, np.clip(width / 2 + 0.5 - dist, 0.0, 1.0), color)
        return
    sd = _signed_distance(kind, x - rect.x, y - rect.y, rect.w, rect.h)
    if filled:
        _paint(frame, x0, y0, np.clip(0.5 - sd, 0.0, 1.0), color)
        border = max(2, width // 2)
        ring = np.clip(0.5 - np.abs(sd + border / 2) + border / 2, 0.0, 1.0)
        _paint(frame, x0, y0, ring, _darker(color))
    else:
        ring = np.clip(0.5 - np.abs(sd + width / 2) + width / 2, 0.0, 1.0)
        _paint(frame, x0, y0, ring, color)
