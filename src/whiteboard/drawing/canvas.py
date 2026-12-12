"""The drawing canvas: strokes, shapes, eraser, undo / redo / clear (subsystem 06)."""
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


class Canvas:
    """``background`` with 3 values gives a BGR image, with 4 a BGRA layer (0,0,0,0 = transparent)."""

    def __init__(self, width: int, height: int,
                 background: tuple[int, ...] = (0, 0, 0)) -> None:
        self._background = background
        self._history: list[_Stroke | None] = []   # finished strokes; None = "clear"
        self._undone: list[_Stroke | None] = []    # for redo
        self._current: _Stroke | None = None       # stroke in progress
        self._before: np.ndarray | None = None     # image when the stroke started
        self._image = np.full((height, width, len(background)), background, dtype=np.uint8)
        self.version = 0                           # changes every time the image changes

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

    def cancel(self) -> None:
        """Forget the stroke in progress."""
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
        """Cancel the stroke in progress if any, otherwise remove the last action."""
        if self._current is not None:
            self.cancel()
        elif self._history:
            self._undone.append(self._history.pop())
            self._redraw()
        else:
            return False
        return True

    def redo(self) -> bool:
        if self._current is not None or not self._undone:
            return False
        self._history.append(self._undone.pop())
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

    def _paint(self, stroke: _Stroke) -> None:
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

    def _redraw(self) -> None:
        """Rebuild the image from the history, starting after the last "clear"."""
        self._image[:] = self._background
        start = max((i + 1 for i, s in enumerate(self._history) if s is None), default=0)
        for stroke in self._history[start:]:
            self._paint(stroke)
        self.version += 1