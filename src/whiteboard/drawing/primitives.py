"""Drawing primitives written with NumPy only (subsystem 06).

All functions modify the image in place and clip silently at the image borders.
"""
from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

Image = NDArray[np.uint8]
Color = tuple[int, int, int]


def draw_disk(image: Image, center: tuple[float, float], radius: int, color: Color) -> None:
    """Fill every pixel whose distance to `center` is <= radius."""
    height, width = image.shape[:2]
    cx, cy = round(center[0]), round(center[1])
    radius = max(int(radius), 0)

    # Work only on the small square around the disk, clipped to the image.
    x0, x1 = max(cx - radius, 0), min(cx + radius + 1, width)
    y0, y1 = max(cy - radius, 0), min(cy + radius + 1, height)
    if x0 >= x1 or y0 >= y1:
        return                                   # entirely outside the image

    yy, xx = np.ogrid[y0:y1, x0:x1]
    inside = (xx - cx) ** 2 + (yy - cy) ** 2 <= radius ** 2
    region = image[y0:y1, x0:x1]                 # a view: writing to it writes to `image`
    region[inside] = color


def draw_line(image: Image, p0: tuple[float, float], p1: tuple[float, float],
              color: Color, thickness: int) -> None:
    """Line between p0 and p1 (both included), `thickness` pixels wide.

    Same idea as Bresenham: one pixel per step along the longer axis. Here all the steps are
    computed at once with NumPy (a DDA), which is much faster in Python than a pixel-by-pixel loop.
    """
    height, width = image.shape[:2]
    x0, y0 = round(p0[0]), round(p0[1])
    x1, y1 = round(p1[0]), round(p1[1])

    steps = max(abs(x1 - x0), abs(y1 - y0)) + 1          # number of pixels on the line
    xs = np.rint(np.linspace(x0, x1, steps)).astype(int)
    ys = np.rint(np.linspace(y0, y1, steps)).astype(int)

    # Thickness: stamp the line shifted by every offset of a small disk (radius = thickness // 2).
    # All offsets are applied at once with NumPy broadcasting (a Python loop over them is very slow
    # for thick pens); they are processed in blocks to limit the memory used.
    radius = max(int(thickness) // 2, 0)
    oy, ox = np.mgrid[-radius:radius + 1, -radius:radius + 1]
    keep = ox * ox + oy * oy <= radius * radius
    ox, oy = ox[keep], oy[keep]
    block = max(1, 200_000 // ox.size)                   # line pixels handled per block
    for start in range(0, steps, block):
        px = (xs[start:start + block, None] + ox).ravel()
        py = (ys[start:start + block, None] + oy).ravel()
        valid = (px >= 0) & (px < width) & (py >= 0) & (py < height)
        image[py[valid], px[valid]] = color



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
