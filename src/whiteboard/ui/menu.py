"""Menu data structure, layout, hit-testing, navigation and drawing (subsystem 08).

The menu is described as DATA (a tree of ``MenuItem``), never as drawing code: to add a
button you add a ``MenuItem`` to the list, nothing else.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.drawing import Color, draw_rounded_rect, draw_text
from whiteboard.common.types import ClickEvent, ClickKind, PointerSample, Rect

from .geometry import expand_rect

BACK_ID = "__back__"  # id of the automatic "Back" button shown in every submenu


@dataclass
class MenuItem:
    """One button. With ``children`` it opens a submenu; otherwise it emits ``action``."""

    id: str
    label: str
    action: str | None = None  # e.g. "goto:draw", "pen:red", "zoom:in"
    children: list[MenuItem] = field(default_factory=list)


@dataclass(frozen=True)
class MenuStyle:
    """Sizes and colors of the menu (BGR colors). No magic numbers in the code."""

    item_w: int = 520
    item_h: int = 80
    gap: int = 12  # vertical space between two buttons
    min_item_h: int = 30  # buttons never get smaller than this
    title_h: int = 60  # space above the buttons for the title
    bottom_margin: int = (
        24  # free space under the last button (a projector may crop the edge)
    )
    hit_margin: int = 5  # buttons are this much easier to hit (must be < gap / 2)
    press_seconds: float = 0.25  # how long the "pressed" color stays
    radius: int = 14  # corner radius of the buttons
    label_scale: float = 1.2  # text size of the button labels
    shadow_offset: int = 5  # drop shadow under each button (0 = none)
    # Colors are BGR. A dark navy / blue palette: readable from far away, not glaring on a
    # white board, and far from skin tones.
    color_normal: Color = (84, 62, 44)
    color_hover: Color = (160, 112, 52)
    color_pressed: Color = (86, 170, 70)
    color_outline: Color = (130, 104, 78)
    color_outline_hover: Color = (240, 200, 120)
    color_outline_pressed: Color = (170, 235, 150)
    color_accent: Color = (240, 200, 120)  # underline of the title
    color_text: Color = (255, 255, 255)

    def __post_init__(self) -> None:
        if (
            min(self.item_w, self.item_h, self.min_item_h, self.title_h) <= 0
            or self.gap < 0
        ):
            raise ValueError("menu sizes must be positive (gap may be 0)")
        if self.bottom_margin < 0 or self.radius < 0 or self.shadow_offset < 0:
            raise ValueError("bottom_margin, radius and shadow_offset must be >= 0")
        if self.hit_margin < 0 or 2 * self.hit_margin >= max(self.gap, 1):
            # Otherwise the enlarged zones of two neighbouring buttons would overlap.
            raise ValueError(
                f"hit_margin must be >= 0 and < gap / 2, got {self.hit_margin}"
            )


class Menu:
    """A menu with submenus. Left click activates, right click goes back one level."""

    def __init__(
        self,
        root: list[MenuItem],
        area: Rect,
        style: MenuStyle | None = None,
        clock: Callable[[], float] = time.monotonic,
        root_title: str = "Main menu",
    ) -> None:
        if not root:
            raise ValueError("the menu needs at least one item")
        _check_unique_ids(root)
        self.root = root
        self.root_title = root_title
        self.area = area
        self.style = style or MenuStyle()
        self._clock = clock  # injected so tests can fake time
        self._path: list[MenuItem] = []  # submenus opened so far (empty = main menu)
        self._hover: str | None = None
        self._pressed: str | None = None
        self._pressed_until = 0.0

    # ------------------------------------------------------------------ what is shown
    def _items(self) -> list[MenuItem]:
        """Items of the menu level currently shown (plus an automatic Back in submenus)."""
        if not self._path:
            return self.root
        return [*self._path[-1].children, MenuItem(BACK_ID, "< Back")]

    def title(self) -> str:
        """Name of the current level: 'Main menu' or the label of the open submenu."""
        return self._path[-1].label if self._path else self.root_title

    @property
    def at_root(self) -> bool:
        """True when the first level of the menu is shown (no submenu opened)."""
        return not self._path

    def layout(self) -> dict[str, Rect]:
        """Rectangle of each visible button, stacked vertically and centered in the area.

        Buttons keep their normal height; if they would not fit they shrink, but never
        below ``min_item_h`` (then the last ones may go past the bottom of the area).
        """
        s = self.style
        items = self._items()
        n = len(items)
        available = self.area.h - s.title_h - s.bottom_margin
        h = min(s.item_h, (available - (n - 1) * s.gap) // n)
        h = max(h, s.min_item_h)
        total = n * h + (n - 1) * s.gap
        x = self.area.x + (self.area.w - s.item_w) // 2
        y = self.area.y + s.title_h + max(0, (available - total) // 2)
        return {
            item.id: Rect(x, y + i * (h + s.gap), s.item_w, h)
            for i, item in enumerate(items)
        }

    def item_at(self, xy: tuple[float, float]) -> str | None:
        """Id of the button under the point (with the hit margin), or None."""
        for item_id, rect in self.layout().items():
            if expand_rect(rect, self.style.hit_margin).contains(xy):
                return item_id
        return None

    # ------------------------------------------------------------------ interaction
    def handle_click(self, click: ClickEvent) -> str | None:
        """Left click selects/activates, right click goes back one level.

        Returns the action of the activated item, or None (navigation, or click on nothing).
        """
        if click.kind is ClickKind.RIGHT:
            self._back()
            return None
        item_id = self.item_at(click.board_xy)
        if item_id is None:
            return None
        if item_id == BACK_ID:
            self._back()
            return None
        item = next(i for i in self._items() if i.id == item_id)
        if item.children:  # opens a submenu
            self._path.append(item)
            self._hover = None
            return None
        self._pressed = item_id  # pressed feedback for a normal button
        self._pressed_until = self._clock() + self.style.press_seconds
        return item.action

    def _back(self) -> None:
        if self._path:
            self._path.pop()
            self._hover = None

    def hover(self, pointer: PointerSample | None) -> str | None:
        """Update and return the id of the button under the pointer (None if lost/outside)."""
        if pointer is None or not pointer.visible or pointer.board_xy is None:
            self._hover = None
        else:
            self._hover = self.item_at(pointer.board_xy)
        return self._hover

    def reset(self) -> None:
        """Back to the main menu."""
        self._path.clear()
        self._hover = None
        self._pressed = None

    # ------------------------------------------------------------------ drawing
    def draw(self, frame: NDArray[np.uint8]) -> None:
        """Draw the title (with an accent underline) and the buttons of the current level."""
        s = self.style
        cx = self.area.x + self.area.w // 2
        layout = self.layout()
        top = next(
            iter(layout.values())
        ).y  # y of the first button: the title sits just above it
        draw_text(frame, self.title(), (cx, top - 46), 1.5, s.color_text, 2, "center")
        draw_rounded_rect(frame, cx - 45, top - 16, 90, 4, 2, fill=s.color_accent)
        pressed_now = self._pressed is not None and self._clock() < self._pressed_until
        labels = {item.id: item.label for item in self._items()}
        for item_id, rect in layout.items():
            if pressed_now and item_id == self._pressed:
                state = "pressed"
            elif item_id == self._hover:
                state = "hover"
            else:
                state = "normal"
            draw_button(frame, rect, labels[item_id], state, s)


def draw_button(
    frame: NDArray[np.uint8], rect: Rect, label: str, state: str, style: MenuStyle
) -> None:
    """Draw one button: soft shadow, rounded body, outline and centered label.

    ``state`` is ``"normal"``, ``"hover"`` or ``"pressed"`` and picks the colors.
    """
    fill, outline = {
        "normal": (style.color_normal, style.color_outline),
        "hover": (style.color_hover, style.color_outline_hover),
        "pressed": (style.color_pressed, style.color_outline_pressed),
    }[state]
    off = style.shadow_offset
    if off > 0:  # two stacked translucent shapes imitate a soft shadow
        draw_rounded_rect(
            frame,
            rect.x - 1,
            rect.y + off,
            rect.w + 2,
            rect.h + 2,
            style.radius + 1,
            (0, 0, 0),
            alpha=0.18,
        )
        draw_rounded_rect(
            frame,
            rect.x + 2,
            rect.y + off // 2 + 1,
            rect.w - 4,
            rect.h,
            style.radius,
            (0, 0, 0),
            alpha=0.22,
        )
    draw_rounded_rect(
        frame, rect.x, rect.y, rect.w, rect.h, style.radius, fill, outline, 2
    )
    draw_text(
        frame,
        label,
        (rect.x + rect.w // 2, rect.y + rect.h // 2),
        style.label_scale,
        style.color_text,
        2,
        "center",
    )


def _check_unique_ids(items: list[MenuItem]) -> None:
    """Raise ValueError if two items share an id (ids are used as dictionary keys)."""
    seen: set[str] = set()
    stack = list(items)
    while stack:
        item = stack.pop()
        if item.id in seen or item.id == BACK_ID:
            raise ValueError(f"duplicate or reserved menu item id: {item.id!r}")
        seen.add(item.id)
        stack.extend(item.children)
