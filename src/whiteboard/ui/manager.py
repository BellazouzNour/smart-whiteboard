"""UIManager: the menu plus an always-visible toolbar (Home, Reset)."""

from __future__ import annotations

import time
from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.types import (
    BoardSpec,
    ClickEvent,
    ClickKind,
    PointerSample,
    Rect,
)

from .geometry import expand_rect
from .menu import Menu, MenuItem, MenuStyle, draw_button
from .structure import default_menu_items

TOOLBAR_H = 80  # height of the top bar
TOOLBAR_BTN_W = 150
TOOLBAR_BTN_H = 56
TOOLBAR_MARGIN = 12


class UIManager:
    """What ``app`` talks to. Clicks go in, a list of actions (strings) comes out.

    The toolbar (Home, Reset) is ALWAYS active, whatever screen is shown. The menu itself
    only reacts when ``menu_visible`` is True (``app`` sets it when the MENU screen is active).
    """

    def __init__(
        self,
        board: BoardSpec,
        items: list[MenuItem] | None = None,
        style: MenuStyle | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.board = board
        self.style = style or MenuStyle()
        area = Rect(0, TOOLBAR_H, board.width, board.height - TOOLBAR_H)
        self.menu = Menu(items or default_menu_items(), area, self.style, clock)
        self.menu_visible = True
        # toolbar buttons: name -> (rectangle, label, action), placed at the top-right corner
        y = (TOOLBAR_H - TOOLBAR_BTN_H) // 2
        x_reset = board.width - TOOLBAR_MARGIN - TOOLBAR_BTN_W
        x_home = x_reset - TOOLBAR_MARGIN - TOOLBAR_BTN_W
        self._toolbar = {
            "home": (
                Rect(x_home, y, TOOLBAR_BTN_W, TOOLBAR_BTN_H),
                "Home",
                "menu:home",
            ),
            "reset": (
                Rect(x_reset, y, TOOLBAR_BTN_W, TOOLBAR_BTN_H),
                "Reset",
                "app:reset",
            ),
        }
        self._hover_toolbar: str | None = None

    def _toolbar_at(self, xy: tuple[float, float]) -> str | None:
        margin = self.style.hit_margin
        for name, (rect, _label, _action) in self._toolbar.items():
            if expand_rect(rect, margin).contains(xy):
                return name
        return None

    def handle_click(self, click: ClickEvent) -> list[str]:
        """Return the actions triggered by this click (possibly none)."""
        if click.kind is ClickKind.LEFT:
            name = self._toolbar_at(click.board_xy)
            if name is not None:
                self.menu.reset()  # Home and Reset both return to the main menu
                return [self._toolbar[name][2]]
        if self.menu_visible:
            action = self.menu.handle_click(click)
            if action is not None:
                return [action]
        return []

    def draw(self, frame: NDArray[np.uint8], pointer: PointerSample | None) -> None:
        """Draw the toolbar and, if visible, the menu (with hover highlight)."""
        if pointer is None or not pointer.visible or pointer.board_xy is None:
            self._hover_toolbar = None
        else:
            self._hover_toolbar = self._toolbar_at(pointer.board_xy)
        s = self.style
        for name, (rect, label, _action) in self._toolbar.items():
            state = "hover" if name == self._hover_toolbar else "normal"
            draw_button(frame, rect, label, state, s)
        if self.menu_visible:
            self.menu.hover(pointer)
            self.menu.draw(frame)
