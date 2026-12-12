"""Real geometric shapes for the drawing window (subsystem 09): rectangle, ellipse, triangle, line, arrow.

Everything is computed with NumPy, like ``common/drawing``: for each pixel near the shape we compute the
signed distance to its border (negative inside), and the distance becomes an anti-aliased coverage in
[0, 1]. A shape is described by its bounding box ``Rect`` (what the user drags out, like in Paint), so it
can be resized by drawing it again and moved as one object (see ``objects.py``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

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
        sd = np.full(x.shape, -1e9, dtype=np.float32)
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


@dataclass(frozen=True)
class Sprite:
    """A shape drawn once on a transparent background: it is only blended on the frame afterwards.

    ``rgb`` holds the premultiplied color, ``solid`` marks the fully opaque pixels (copied directly) and
    ``edge`` the few partly transparent ones (anti-aliased border): (rows, columns, alpha, premultiplied color).
    """

    rgb: NDArray[np.uint8]
    solid: NDArray[np.bool_]
    edge: tuple[NDArray, NDArray, NDArray, NDArray]
    pad: int

    @property
    def size(self) -> tuple[int, int]:
        return self.rgb.shape[1], self.rgb.shape[0]


def _sprite_pad(width: int) -> int:
    return int(max(width, 14)) + 3  # room for the thick lines and the head of an arrow


@lru_cache(maxsize=96)
def shape_sprite(
    kind: str, w: int, h: int, color: Color, width: int, filled: bool, line_from: tuple[int, int]
) -> Sprite:
    """Draw a shape of a box w x h (with a margin) on a transparent background. Cached: the picture of a
    shape does not depend on where it is, so moving it costs a blend and not a new drawing."""
    if kind not in SHAPE_KINDS:
        raise ValueError(f"unknown shape {kind!r}, expected one of {SHAPE_KINDS}")
    pad = _sprite_pad(width)
    sw, sh = w + 2 * pad, h + 2 * pad
    x = (np.arange(sw, dtype=np.float32) + (0.5 - pad))[None, :]  # pixel centers in the box coordinates
    y = (np.arange(sh, dtype=np.float32) + (0.5 - pad))[:, None]
    premul = np.zeros((sh, sw, 3), np.float32)
    alpha = np.zeros((sh, sw), np.float32)

    def paint(coverage: NDArray, col: Color) -> None:
        c = coverage[..., None]
        premul[:] = premul * (1.0 - c) + np.asarray(col, np.float32) * c
        alpha[:] = alpha * (1.0 - coverage) + coverage

    if kind in ("line", "arrow"):
        p1, p2 = line_points(Rect(0, 0, w, h), line_from)
        segments = [(p1, p2)] if kind == "line" else arrow_segments(p1, p2, width)
        dist = np.full((sh, sw), 1e9, np.float32)
        for a, b in segments:
            dist = np.minimum(dist, _distance_to_segment(x, y, a, b))
        paint(np.clip(width / 2 + 0.5 - dist, 0.0, 1.0), color)
    else:
        sd = _signed_distance(kind, x, y, w, h)
        if filled:
            paint(np.clip(0.5 - sd, 0.0, 1.0), color)
            border = max(2, width // 2)
            paint(np.clip(0.5 - np.abs(sd + border / 2) + border / 2, 0.0, 1.0), _darker(color))
        else:
            paint(np.clip(0.5 - np.abs(sd + width / 2) + width / 2, 0.0, 1.0), color)
    solid = alpha >= 0.999
    rows, cols = np.nonzero((alpha > 0) & ~solid)
    return Sprite(
        rgb=np.rint(premul).astype(np.uint8),
        solid=solid,
        edge=(rows, cols, alpha[rows, cols], premul[rows, cols]),
        pad=pad,
    )


def blit_sprite(frame: NDArray[np.uint8], sprite: Sprite, x: int, y: int) -> None:
    """Blend a sprite on ``frame`` with its top-left corner at (x, y) (clipped to the frame)."""
    fh, fw = frame.shape[:2]
    w, h = sprite.size
    sx0, sy0 = max(0, -x), max(0, -y)
    sx1, sy1 = min(w, fw - x), min(h, fh - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    roi = frame[y + sy0 : y + sy1, x + sx0 : x + sx1]
    np.copyto(roi, sprite.rgb[sy0:sy1, sx0:sx1], where=sprite.solid[sy0:sy1, sx0:sx1, None])
    rows, cols, alpha, premul = sprite.edge
    if sx0 or sy0 or sx1 < w or sy1 < h:  # clipped: keep the edge pixels that are on the frame
        keep = (rows >= sy0) & (rows < sy1) & (cols >= sx0) & (cols < sx1)
        rows, cols, alpha, premul = rows[keep], cols[keep], alpha[keep], premul[keep]
    if rows.size:
        under = frame[y + rows, x + cols].astype(np.float32)
        frame[y + rows, x + cols] = (premul + under * (1.0 - alpha)[:, None]).astype(np.uint8)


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
    sprite = shape_sprite(kind, rect.w, rect.h, tuple(color), width, filled, tuple(line_from))
    blit_sprite(frame, sprite, rect.x - sprite.pad, rect.y - sprite.pad)
