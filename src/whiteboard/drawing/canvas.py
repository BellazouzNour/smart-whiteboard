"""The drawing canvas: strokes, undo, clear (subsystem 06)."""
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
    def __init__(self, width: int, height: int,
                 background: tuple[int, int, int] = (0, 0, 0)) -> None:
        self._width, self._height, self._background = width, height, background
        self._strokes: list[_Stroke] = []        # finished strokes
        self._current: _Stroke | None = None     # stroke in progress
        self._image = self._blank()

    # --- stroke life cycle -------------------------------------------------
    def begin_stroke(self, pen: Pen, xy: Point) -> None:
        """Put the pen down. A stroke already in progress is finished first."""
        if self._current is not None:
            self.end_stroke()
        self._current = _Stroke(pen, [xy])
        draw_disk(self._image, xy, pen.thickness // 2, pen.color_bgr)   # a single click leaves a dot

    def add_point(self, xy: Point) -> None:
        """Extend the stroke in progress. Ignored when the pen is up."""
        if self._current is None:
            return
        previous = self._current.points[-1]
        self._current.points.append(xy)
        draw_line(self._image, previous, xy, self._current.pen.color_bgr, self._current.pen.thickness)

    def end_stroke(self) -> None:
        """Lift the pen."""
        if self._current is not None:
            self._strokes.append(self._current)
            self._current = None

    @property
    def is_drawing(self) -> bool:
        return self._current is not None

    # --- editing -----------------------------------------------------------
    def clear(self) -> None:
        self._strokes.clear()
        self._current = None
        self._image = self._blank()

    def undo(self) -> None:
        """Remove the stroke in progress if any, otherwise the last finished stroke."""
        if self._current is not None:
            self._current = None
        elif self._strokes:
            self._strokes.pop()
        else:
            return
        self._redraw()

    # --- output ------------------------------------------------------------
    def render(self) -> NDArray[np.uint8]:
        """The image (H, W, 3) BGR. A copy, so callers cannot damage the canvas."""
        return self._image.copy()

    # --- internals ---------------------------------------------------------
    def _blank(self) -> NDArray[np.uint8]:
        return np.full((self._height, self._width, 3), self._background, dtype=np.uint8)

    def _redraw(self) -> None:
        """Rebuild the image from the stored strokes (needed after undo)."""
        self._image = self._blank()
        stroke_list = self._strokes + ([self._current] if self._current else [])
        for stroke in stroke_list:
            pen = stroke.pen
            draw_disk(self._image, stroke.points[0], pen.thickness // 2, pen.color_bgr)
            for a, b in zip(stroke.points, stroke.points[1:]):
                draw_line(self._image, a, b, pen.color_bgr, pen.thickness)