"""The drawing canvas: strokes, pictures, moving, eraser, undo / redo / clear (subsystem 06)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from .pen import Pen
from .primitives import draw_disk, draw_line

Point = tuple[float, float]


@dataclass
class _Stroke:
    pen: Pen
    points: list[Point] = field(default_factory=list)


@dataclass
class _Picture:
    """An image or a text box: premultiplied BGRA pixels, points[0] = top-left corner."""

    pixels: np.ndarray
    points: list[Point]


@dataclass
class _Move:
    item: _Stroke | _Picture
    dx: float
    dy: float


def _shift(item, dx: float, dy: float) -> None:
    item.points = [(x + dx, y + dy) for x, y in item.points]


def _hit(item, x: float, y: float) -> bool:
    """Is the page point (x, y) on this object?"""
    if isinstance(item, _Picture):
        x0, y0 = item.points[0]
        height, width = item.pixels.shape[:2]
        return x0 <= x < x0 + width and y0 <= y < y0 + height
    pts = np.array(item.points, float)
    if len(pts) > 2 and np.abs(pts[0] - pts[-1]).max() < 1:  # closed shape: the inside counts
        return bool(np.all(pts.min(0) <= (x, y)) and np.all(pts.max(0) >= (x, y)))
    a, b = (pts[:-1], pts[1:]) if len(pts) > 1 else (pts, pts)
    ab, ap = b - a, np.array((x, y)) - a
    t = np.clip((ap * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
    return bool(np.linalg.norm(ap - t[:, None] * ab, axis=1).min() <= item.pen.thickness / 2 + 12)


class Canvas:
    """``background`` with 3 values gives a BGR image, with 4 a BGRA layer (0,0,0,0 = transparent)."""

    def __init__(self, width: int, height: int,
                 background: tuple[int, ...] = (0, 0, 0)) -> None:
        self._background = background
        self._history: list = []                   # strokes, pictures, moves; None = "clear"
        self._undone: list = []                    # for redo
        self._current: _Stroke | None = None       # stroke in progress
        self._before: np.ndarray | None = None     # image without the stroke / moved object
        self._image = np.full((height, width, len(background)), background, dtype=np.uint8)
        self.version = 0                           # changes every time the image changes
        self._moving: _Stroke | _Picture | None = None
        self._origin: list[Point] = []

    # --- stroke life cycle -------------------------------------------------
    def begin_stroke(self, pen: Pen, xy: Point) -> None:
        """Put the pen down. A stroke already in progress is finished first."""
        self.end_stroke()
        self._before = self._image.copy()
        self._current = _Stroke(pen, [xy])
        self._paint(self._current)                 # a single click leaves a dot
        self.version += 1

    def add_point(self, xy: Point) -> None:
        """Extend the stroke in progress. Ignored when the pen is up."""
        if self._current is None:
            return
        previous = self._current.points[-1]
        self._current.points.append(xy)
        pen = self._current.pen
        if pen.alpha < 1:                          # repaint, so the overlaps do not get darker
            self._image[:] = self._before
            self._paint(self._current)
        else:
            draw_line(self._image, previous, xy, self._color(pen), pen.thickness)
        self.version += 1

    def set_points(self, points: list[Point]) -> None:
        """Replace the whole stroke in progress (shape being resized, smoothed stroke)."""
        if self._current is None:
            return
        self._current.points = list(points)
        self._image[:] = self._before
        self._paint(self._current)
        self.version += 1

    def end_stroke(self) -> None:
        """Lift the pen."""
        if self._current is not None:
            self._history.append(self._current)
            self._undone.clear()
            self._current = self._before = None

    # --- images, text boxes, moving objects ----------------------------------
    def add_picture(self, pixels: np.ndarray, x: float, y: float) -> None:
        self.end_stroke()
        item = _Picture(pixels, [(x, y)])
        self._history.append(item)
        self._undone.clear()
        self._paint(item)
        self.version += 1

    def begin_move(self, x: float, y: float) -> bool:
        """Grab the topmost object under (x, y). False if there is none."""
        self.end_stroke()
        for item in reversed(self._history[self._start_index():]):
            if isinstance(item, _Move) or (isinstance(item, _Stroke) and item.pen.erase):
                continue
            if _hit(item, x, y):
                self._moving, self._origin = item, item.points
                self._redraw(skip=item)
                self._before = self._image.copy()  # everything except the grabbed object
                self._paint(item)
                return True
        return False

    def move_by(self, dx: float, dy: float) -> None:
        """Place the grabbed object at (dx, dy) from where it was."""
        if self._moving is not None:
            self._moving.points = [(x + dx, y + dy) for x, y in self._origin]
            self._image[:] = self._before
            self._paint(self._moving)
            self.version += 1

    def end_move(self) -> None:
        item, self._moving, self._before = self._moving, None, None
        if item is None:
            return
        dx = item.points[0][0] - self._origin[0][0]
        dy = item.points[0][1] - self._origin[0][1]
        if dx or dy:
            self._history.append(_Move(item, dx, dy))
            self._undone.clear()
        self._redraw()

    def cancel(self) -> None:
        """Forget the stroke or the move in progress."""
        if self._moving is not None:
            self._moving.points = self._origin
            self._moving = self._before = None
            self._redraw()
        if self._current is not None:
            self._image[:] = self._before
            self._current = self._before = None
            self.version += 1

    @property
    def is_drawing(self) -> bool:
        return self._current is not None

    # --- editing -----------------------------------------------------------
    def clear(self) -> None:
        """Erase everything (can be undone)."""
        self.cancel()
        if self._history and self._history[-1] is not None:
            self._history.append(None)
            self._undone.clear()
            self._redraw()

    def undo(self) -> bool:
        """Cancel what is in progress if any, otherwise remove the last action."""
        if self._current is not None or self._moving is not None:
            self.cancel()
        elif self._history:
            entry = self._history.pop()
            if isinstance(entry, _Move):
                _shift(entry.item, -entry.dx, -entry.dy)
            self._undone.append(entry)
            self._redraw()
        else:
            return False
        return True

    def redo(self) -> bool:
        if self._current is not None or not self._undone:
            return False
        entry = self._undone.pop()
        if isinstance(entry, _Move):
            _shift(entry.item, entry.dx, entry.dy)
        self._history.append(entry)
        self._redraw()
        return True

    # --- output ------------------------------------------------------------
    @property
    def image(self) -> NDArray[np.uint8]:
        """The live pixels (no copy, always the same array): for display only."""
        return self._image

    def render(self) -> NDArray[np.uint8]:
        """A copy of the image, so callers cannot damage the canvas."""
        return self._image.copy()

    # --- internals ---------------------------------------------------------
    def _color(self, pen: Pen) -> tuple[int, ...]:
        if pen.erase:
            return self._background
        return pen.color_bgr if len(self._background) == 3 else (*pen.color_bgr, 255)

    def _paint(self, stroke: _Stroke | _Picture) -> None:
        if isinstance(stroke, _Picture):
            self._paste(stroke)
            return
        pen, points = stroke.pen, stroke.points
        see_through = pen.alpha < 1
        target = np.zeros(self._image.shape[:2], np.uint8) if see_through else self._image
        color = 255 if see_through else self._color(pen)
        draw_disk(target, points[0], pen.thickness // 2, color)
        for a, b in zip(points, points[1:]):
            draw_line(target, a, b, color, pen.thickness)
        if see_through:
            self._blend(target, points, pen)

    def _blend(self, mask: np.ndarray, points: list[Point], pen: Pen) -> None:
        """Source-over blending, only around the stroke: out = src.a + dst.(1 - a)."""
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        reach = pen.thickness // 2 + 2
        x0, y0 = max(int(min(xs)) - reach, 0), max(int(min(ys)) - reach, 0)
        x1, y1 = max(int(max(xs)) + reach + 1, 0), max(int(max(ys)) + reach + 1, 0)
        a = (mask[y0:y1, x0:x1] > 0)[..., None] * np.float32(pen.alpha)
        src = np.array(self._color(pen), np.float32)
        dst = self._image[y0:y1, x0:x1]
        dst[:] = np.rint(src * a + dst * (1.0 - a)).astype(np.uint8)

    def _paste(self, picture: _Picture) -> None:
        """Premultiplied source-over, clipped to the page: out = src + dst.(1 - a)."""
        height, width, channels = self._image.shape
        h, w = picture.pixels.shape[:2]
        x, y = (round(v) for v in picture.points[0])
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, width), min(y + h, height)
        if x0 >= x1 or y0 >= y1:
            return
        src = picture.pixels[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
        dst = self._image[y0:y1, x0:x1]
        out = src[..., :channels] + dst * (1.0 - src[..., 3:4] / 255.0)
        dst[:] = np.clip(np.rint(out), 0, 255).astype(np.uint8)

    def _start_index(self) -> int:
        """Index of the first entry after the last "clear"."""
        return max((i + 1 for i, s in enumerate(self._history) if s is None), default=0)

    def _redraw(self, skip=None) -> None:
        """Rebuild the image from the history, starting after the last "clear"."""
        self._image[:] = self._background
        for entry in self._history[self._start_index():]:
            if entry is not skip and not isinstance(entry, _Move):
                self._paint(entry)
        self.version += 1