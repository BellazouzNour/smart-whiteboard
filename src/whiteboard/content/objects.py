"""Draggable objects (subsystem 09): pick on a click, follow the pointer, drop on the next click.

The remote has only two buttons, so a drag is made of two clicks: the first click on an object
*picks* it, the object then follows the pointer (``follow``), and the next click *drops* it where
it is. Nothing here depends on a window or on a camera: the application calls ``click`` with the
position of the click and ``follow`` with the position of the pointer at every frame.

An object is a labelled block or a real shape (rectangle, ellipse, triangle, line, arrow) or a text
box. The teacher creates shapes in the Draw window like in Paint; the application adds them with
``ObjectLayer.add`` and they can then be moved like any other object.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.drawing import Color, draw_rounded_rect, draw_text, fill_rect, text_size
from whiteboard.common.types import Point, Rect

from .shapes import (
    SHAPE_KINDS,
    draw_shape,
    ellipse_contains,
    line_points,
    segment_distance,
    triangle_contains,
)

KINDS = ("block", "text", *SHAPE_KINDS)
TEXT_PAD = (10, 6)  # horizontal and vertical room around the text of a text box
MIN_TEXT_SIZE = (70, 40)
SELECTION_COLOR: Color = (200, 120, 30)  # BGR, the blue of the interface


def text_scale(width: int) -> float:
    """Font scale of a text box from the thickness chosen in the interface (thin 3, medium 8, thick 14)."""
    return 0.5 + 0.085 * width


@dataclass
class DraggableObject:
    """Something that can be moved. ``rect`` is its current box (position and size).

    ``kind`` is ``"block"`` (a labelled box), ``"text"`` (a text box), or a shape of
    ``whiteboard.content.shapes`` (``"rect"``, ``"ellipse"``, ``"triangle"``, ``"line"``, ``"arrow"``).
    """

    id: str
    rect: Rect
    label: str = ""
    color: Color = (235, 200, 150)  # BGR fill / line color
    kind: str = "block"
    filled: bool = False  # closed shapes: filled with ``color`` or only the border
    width: int = 4  # thickness of the border / of the line (and of the text)
    text: str = ""  # content of a text box
    line_from: tuple[int, int] = (0, 0)  # line / arrow: starting corner of the box (0 or 1 for x and y)

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"object {self.id!r}: unknown kind {self.kind!r}, expected one of {KINDS}")
        if self.rect.w <= 0 or self.rect.h <= 0:
            raise ValueError(f"object {self.id!r}: size must be positive, got {self.rect.w}x{self.rect.h}")
        if self.kind == "text":
            self.set_text(self.text)

    @property
    def center(self) -> Point:
        return (self.rect.x + self.rect.w / 2, self.rect.y + self.rect.h / 2)

    def contains(self, xy: Point) -> bool:
        """True if the point is on the object (on the real shape: a thin line is picked near the line only)."""
        if self.kind == "ellipse":
            return ellipse_contains(self.rect, xy)
        if self.kind == "triangle":
            return triangle_contains(self.rect, xy)
        if self.kind in ("line", "arrow"):
            p1, p2 = line_points(self.rect, self.line_from)
            return segment_distance(xy, p1, p2) <= max(self.width / 2 + 4, 14)  # easy to hit with a pointer
        return self.rect.contains(xy)

    def move_to(self, xy: Point) -> None:
        """Put the center of the object at ``xy`` (the size does not change)."""
        self.rect = Rect(round(xy[0] - self.rect.w / 2), round(xy[1] - self.rect.h / 2), self.rect.w, self.rect.h)

    def set_text(self, text: str) -> None:
        """Change the text of a text box; the box grows or shrinks around it, its top-left corner stays."""
        self.text = text
        w, h = text_size(text or "M", text_scale(self.width), 2)
        self.rect = Rect(
            self.rect.x,
            self.rect.y,
            max(MIN_TEXT_SIZE[0], w + 2 * TEXT_PAD[0]),
            max(MIN_TEXT_SIZE[1], h + 2 * TEXT_PAD[1] + 8),
        )


class ObjectLayer:
    """A set of draggable objects. The last object of the list is drawn on top (and picked first).

    ``bounds`` (optional) keeps the objects inside a part of the board, for example the content
    area of the window: a dropped object can never be lost outside of it.
    """

    def __init__(self, objects: list[DraggableObject] | None = None, bounds: Rect | None = None) -> None:
        objects = list(objects or [])
        ids = [o.id for o in objects]
        if len(set(ids)) != len(ids):
            raise ValueError(f"object ids must be unique, got {ids}")
        self.objects = objects
        self.bounds = bounds
        self._start = {o.id: o.rect for o in self.objects}  # for ``reset``
        self._held: DraggableObject | None = None
        self._offset: Point = (0.0, 0.0)  # pointer minus center at the moment of the pick
        self._counter = 0
        self.selected: DraggableObject | None = None  # last picked / created object (the one ``delete_selected`` removes)
        self.editing: DraggableObject | None = None  # the text box being typed in (shown with a cursor)

    @property
    def held(self) -> DraggableObject | None:
        """The object that follows the pointer now, or None."""
        return self._held

    @property
    def holding(self) -> bool:
        return self._held is not None

    # ------------------------------------------------------------------ adding and removing
    def new_id(self, prefix: str = "obj") -> str:
        """An id that no object of the layer uses."""
        used = {o.id for o in self.objects}
        while True:
            self._counter += 1
            candidate = f"{prefix}{self._counter}"
            if candidate not in used:
                return candidate

    def add(self, obj: DraggableObject) -> DraggableObject:
        """Put a new object on top and select it."""
        if any(o.id == obj.id for o in self.objects):
            raise ValueError(f"an object with the id {obj.id!r} already exists")
        self.objects.append(obj)
        self.selected = obj
        return obj

    def remove(self, obj: DraggableObject) -> None:
        """Remove an object (it is dropped first if it is held)."""
        if obj not in self.objects:
            return
        self.objects.remove(obj)
        if self._held is obj:
            self._held = None
        if self.selected is obj:
            self.selected = None
        if self.editing is obj:
            self.editing = None

    def delete_selected(self) -> bool:
        """Remove the selected object. Returns False if nothing was selected."""
        if self.selected is None:
            return False
        self.remove(self.selected)
        return True

    def clear(self) -> None:
        """Remove every object."""
        self.objects.clear()
        self._held = self.selected = self.editing = None

    # ------------------------------------------------------------------ picking and moving
    def pick(self, xy: Point) -> DraggableObject | None:
        """The topmost object under the point, or None. Does not change anything."""
        for obj in reversed(self.objects):
            if obj.contains(xy):
                return obj
        return None

    def click(self, xy: Point) -> bool:
        """The click of the remote: picks the object under the point, or drops the held one.

        Returns True if the click was used (an object was picked or dropped), False if it hit
        nothing, so the application can give the click to something else.
        """
        if self._held is not None:
            self.follow(xy)
            self._held = None
            return True
        obj = self.pick(xy)
        if obj is None:
            return False
        self._held = self.selected = obj
        cx, cy = obj.center
        self._offset = (xy[0] - cx, xy[1] - cy)  # the object does not jump under the pointer
        self.objects.remove(obj)
        self.objects.append(obj)  # on top of the others
        return True

    def follow(self, xy: Point) -> None:
        """Move the held object with the pointer (does nothing if no object is held)."""
        if self._held is None:
            return
        self._held.move_to((xy[0] - self._offset[0], xy[1] - self._offset[1]))
        if self.bounds is not None:
            self._held.rect = self._clamped(self._held.rect)

    def drop(self) -> None:
        """Let go of the held object where it is (for example when the window is left)."""
        self._held = None

    def reset(self) -> None:
        """Back to the start: only the first objects, at their first positions, nothing held."""
        self._held = self.selected = self.editing = None
        self.objects = [o for o in self.objects if o.id in self._start]
        for obj in self.objects:
            obj.rect = self._start[obj.id]

    def _clamped(self, r: Rect) -> Rect:
        b = self.bounds
        assert b is not None
        x = min(max(r.x, b.x), max(b.x, b.x + b.w - r.w))
        y = min(max(r.y, b.y), max(b.y, b.y + b.h - r.h))
        return Rect(x, y, r.w, r.h)

    # ------------------------------------------------------------------ drawing
    def render(self, frame: NDArray[np.uint8]) -> None:
        """Draw the objects on ``frame`` (in place). The held one is lifted, the selected one has a frame."""
        for obj in self.objects:
            held = obj is self._held
            if obj.kind == "block":
                self._render_block(frame, obj, held)
            elif obj.kind == "text":
                self._render_text(frame, obj)
            else:
                draw_shape(frame, obj.kind, obj.rect, obj.color, obj.width, obj.filled, obj.line_from)
            if held or obj is self.selected:
                self._render_frame(frame, obj, thick=held)

    @staticmethod
    def _render_block(frame: NDArray[np.uint8], obj: DraggableObject, held: bool) -> None:
        r = obj.rect
        radius = max(4, min(r.w, r.h) // 6)
        if held:
            fill_rect(frame, r.x + 6, r.y + 8, r.w, r.h, (60, 60, 60), alpha=0.25)
        draw_rounded_rect(
            frame, r.x, r.y, r.w, r.h, radius, fill=obj.color, outline=(90, 60, 30), thickness=4 if held else 2
        )
        if obj.label:
            scale = max(0.4, min(r.h / 60, (r.w - 16) / max(1, text_size(obj.label, 1.0, 2)[0])))  # fits the box
            draw_text(frame, obj.label, (r.x + r.w // 2, r.y + r.h // 2), scale, (60, 40, 20), 2, anchor="center")

    def _render_text(self, frame: NDArray[np.uint8], obj: DraggableObject) -> None:
        r = obj.rect
        shown = obj.text + ("|" if obj is self.editing else "")
        draw_text(frame, shown, (r.x + TEXT_PAD[0], r.y + TEXT_PAD[1]), text_scale(obj.width), obj.color, 2)

    @staticmethod
    def _render_frame(frame: NDArray[np.uint8], obj: DraggableObject, thick: bool) -> None:
        """A thin box around the object: it is selected (thicker while it is in the hand)."""
        if obj.kind in ("line", "arrow"):
            pad, rect = 8, obj.rect
        else:
            pad, rect = 4, obj.rect
        t = 3 if thick else 1
        x, y, w, h = rect.x - pad, rect.y - pad, rect.w + 2 * pad, rect.h + 2 * pad
        for rx, ry, rw, rh in ((x, y, w, t), (x, y + h - t, w, t), (x, y, t, h), (x + w - t, y, t, h)):
            fill_rect(frame, rx, ry, rw, rh, SELECTION_COLOR, alpha=0.8)
