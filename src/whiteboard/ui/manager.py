"""The interface of the application: a desktop, application windows and their toolbars (subsystem 08).

``UIManager`` knows which screen is shown, draws the window chrome (title bar, toolbars,
palette) and turns clicks into **actions** (texts such as ``pen:red`` or ``lesson:next``) that
``app`` (subsystem 10) interprets. The content of a window (canvas, image, lesson page) is not
drawn here: it belongs to the other subsystems and lives in ``ui.content_area``.

Order of drawing for ``app``: content first (images, lesson page), then ``ui.draw(frame, pointer)``,
then, on the Draw screen only, the strokes of the canvas inside ``ui.content_area``.
"""

from __future__ import annotations

import time
from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.drawing import (
    blit,
    draw_rounded_rect,
    draw_text,
    fill_rect,
    vertical_gradient,
)
from whiteboard.common.types import (
    BoardSpec,
    ClickEvent,
    ClickKind,
    PointerSample,
    Rect,
)

from .desktop import DesktopIcon, default_icons, draw_desktop_icons, make_wallpaper
from .geometry import expand_rect
from .menu import Menu, MenuItem, MenuStyle
from .screens import (
    CARDS_PER_PAGE,
    MAX_THUMBNAILS,
    PAGE_NEXT,
    PAGE_PREVIOUS,
    SCREENS,
    Control,
    DocumentCard,
    content_area,
    desktop_controls,
    documents_controls,
    draw_controls,
    images_controls,
    lesson_controls,
    title_bar_controls,
)
from .structure import settings_menu_items
from .theme import LayoutCtx, Theme
from .widgets import draw_card, draw_pill, draw_stroke, draw_swatch

DEFAULT_TITLES = {
    "draw": "Draw",
    "images": "Images",
    "lesson": "Lesson",
    "documents": "Documents",
    "settings": "Settings",
}
GOTO_SCREEN = {
    "goto:draw": "draw",
    "goto:image": "images",
    "goto:lesson": "lesson",
    "goto:documents": "documents",
    "goto:settings": "settings",
}
DEFAULT_SELECTION: dict[str, object] = {
    "color": "blue",
    "stroke": "medium",
    "pen": False,
    "tool": "pen",  # Draw window: "pen" (freehand), a shape, or "text"
    "fill": False,  # Draw window: closed shapes filled or only their border
    "image": "0",
    "document": "0",
}


class UIManager:
    """Desktop and windows. Left click activates a control, right click goes back in Settings."""

    def __init__(
        self,
        board: BoardSpec,
        items: list[MenuItem] | None = None,
        style: MenuStyle | None = None,
        theme: Theme | None = None,
        icons: list[DesktopIcon] | None = None,
        show_pen_button: bool = False,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.board = board
        self.theme = theme or Theme()
        self.ctx = LayoutCtx(board)
        self.icons = icons if icons is not None else default_icons()
        self.show_pen_button = show_pen_button  # the lesson Pen button, hidden until drawing over a page exists
        self._clock = clock
        self.screen = "desktop"
        self.menu = Menu(
            items if items is not None else settings_menu_items(),
            content_area("settings", self.ctx),
            style,
            clock,
            root_title="Options",
        )
        self._selected: dict[str, object] = dict(DEFAULT_SELECTION)
        self._hover_id: str | None = None
        self._pressed_id: str | None = None
        self._pressed_until = 0.0
        self._lesson_page: tuple[int, int] | None = None
        self._zoom: float | None = None
        self._titles: dict[
            str, str
        ] = {}  # titles chosen by the application, per screen
        self._thumbnails: list[NDArray[np.uint8]] = []
        self._documents: list[DocumentCard] = []
        self._docs_page = 0
        self._wallpaper: NDArray[np.uint8] | None = None  # computed on first use
        self._static: dict[
            str, NDArray[np.uint8]
        ] = {}  # fixed backdrops of the Draw and Settings windows
        self._background = vertical_gradient(
            board.width, board.height, self.theme.bg_top, self.theme.bg_bottom
        )

    # ------------------------------------------------------------------ state given by the application
    @property
    def menu_visible(self) -> bool:
        """True on the screens that are menus (the desktop and Settings)."""
        return self.screen in ("desktop", "settings")

    @property
    def content_area(self) -> Rect:
        """Where the content of the current screen goes (canvas, image, lesson page)."""
        return content_area(self.screen, self.ctx)

    @property
    def selected(self) -> dict[str, object]:
        """Current choices: ``color``, ``stroke``, ``pen`` (bool), ``image`` and ``document`` (indexes as text)."""
        return dict(self._selected)

    @property
    def thumbnail_size(self) -> tuple[int, int]:
        """(width, height) the thumbnails of the Images window must have."""
        return self.ctx.px(160), self.ctx.px(90)

    def set_screen(self, name: str) -> None:
        if name not in SCREENS:
            raise ValueError(f"screen must be one of {SCREENS}, got {name!r}")
        self.screen = name
        self._hover_id = None

    def select(self, group: str, value: object) -> None:
        """Set a choice from outside (for example the image shown), without any click."""
        if group not in DEFAULT_SELECTION:
            raise ValueError(f"unknown selection group {group!r}")
        self._selected[group] = str(value) if group in ("image", "document") else value

    def set_lesson_page(self, index: int, count: int) -> None:
        """Page shown in the lesson window (0-based index): the page number and the enabled arrows."""
        self._lesson_page = (index, count)

    def set_zoom(self, zoom: float | None) -> None:
        """Current zoom (1.0 = whole image): shown in the Images window; Zoom - is disabled at 1.0."""
        self._zoom = zoom

    def set_window_title(self, title: str | None, screen: str | None = None) -> None:
        """Replace the title of a window (None = back to the default title); the current screen by default."""
        name = screen or self.screen
        if name not in SCREENS:
            raise ValueError(f"screen must be one of {SCREENS}, got {name!r}")
        if title:
            self._titles[name] = title
        else:
            self._titles.pop(name, None)
        self._static.clear()  # the title is part of the cached backdrops

    def set_thumbnails(self, images: list[NDArray[np.uint8]]) -> None:
        """Pictures of the strip of the Images window, already of size ``thumbnail_size``."""
        for image in images:
            if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
                raise ValueError(
                    f"a thumbnail must be a (H, W, 3) uint8 image, got {image.shape} {image.dtype}"
                )
        self._thumbnails = list(images[:MAX_THUMBNAILS])

    def set_documents(self, cards: list[DocumentCard]) -> None:
        """The lessons shown in the Documents window (nine per page; the buttons page through more)."""
        self._documents = list(cards)
        last_page = max(0, (len(cards) - 1) // CARDS_PER_PAGE)
        self._docs_page = min(self._docs_page, last_page)

    @property
    def documents_page(self) -> int:
        """Page of the Documents window currently shown (0-based)."""
        return self._docs_page

    def reset(self) -> None:
        """Back to the desktop with the default choices."""
        self.screen = "desktop"
        self._selected = dict(DEFAULT_SELECTION)
        self._docs_page = 0
        self.menu.reset()
        self._hover_id = None
        self._pressed_id = None

    # ------------------------------------------------------------------ controls
    def controls_for(self, screen: str) -> list[Control]:
        """The controls of a screen (also used by the tests and by the layout code)."""
        if screen == "desktop":
            return desktop_controls(self.ctx, self.icons)
        if screen == "draw":
            return draw_controls(self.ctx)
        if screen == "images":
            return images_controls(self.ctx, len(self._thumbnails))
        if screen == "lesson":
            return lesson_controls(self.ctx, self.show_pen_button)
        if screen == "documents":
            return documents_controls(self.ctx, self._documents, self._docs_page)
        if screen == "settings":
            return title_bar_controls(self.ctx)
        raise ValueError(f"unknown screen {screen!r}")

    def _control_at(self, xy: tuple[float, float]) -> Control | None:
        """The control under a point: exact hits first, then hits inside the extra margin."""
        controls = self.controls_for(self.screen)
        for control in controls:
            if control.rect.contains(xy):
                return control
        margin = self.ctx.px(self.theme.hit_margin)
        for control in controls:
            if expand_rect(control.rect, margin).contains(xy):
                return control
        return None

    def _is_disabled(self, control: Control) -> bool:
        if control.action == "lesson:previous":
            return self._lesson_page is not None and self._lesson_page[0] <= 0
        if control.action == "lesson:next":
            return (
                self._lesson_page is not None
                and self._lesson_page[0] >= self._lesson_page[1] - 1
            )
        if control.action == "zoom:out":
            return self._zoom is not None and self._zoom <= 1.0 + 1e-9
        return False

    def _is_selected(self, control: Control) -> bool:
        if control.group is None:
            return False
        if control.toggle:
            return bool(self._selected.get(control.group))
        return self._selected.get(control.group) == control.value

    # ------------------------------------------------------------------ interaction
    def handle_click(self, click: ClickEvent) -> list[str]:
        """Left click activates the control under the pointer; right click goes back in Settings.

        Returns the actions to run (an empty list for a click on nothing, on a decorative icon or on
        a disabled button).
        """
        if click.kind is ClickKind.RIGHT:
            return self._right_click(click)
        control = self._control_at(click.board_xy)
        if control is None:
            if self.screen == "settings":  # the menu of options
                action = self.menu.handle_click(click)
                return [action] if action else []
            return []
        if control.action is None or self._is_disabled(control):
            return []
        return self._activate(control)

    def _right_click(self, click: ClickEvent) -> list[str]:
        if self.screen != "settings":
            return []  # the application decides what a right click means in the other windows
        if self.menu.at_root:  # nothing left to go back to: leave Settings
            self.screen = "desktop"
            return ["menu:home"]
        self.menu.handle_click(click)
        return []

    def _activate(self, control: Control) -> list[str]:
        assert control.action is not None
        self._pressed_id = control.id
        self._pressed_until = self._clock() + self.theme.press_seconds
        if control.action == "app:reset":
            self.reset()
        elif control.action == "menu:home":
            self._go_home()
        elif control.action in (
            PAGE_PREVIOUS,
            PAGE_NEXT,
        ):  # paging inside the Documents window: not an action for app
            last_page = max(0, (len(self._documents) - 1) // CARDS_PER_PAGE)
            step = -1 if control.action == PAGE_PREVIOUS else 1
            self._docs_page = min(max(self._docs_page + step, 0), last_page)
            self._hover_id = None
            return []
        elif control.action in GOTO_SCREEN or control.action.startswith("lesson:open:"):
            # Opening a lesson shows the lesson window, and the card remembers which lesson is open.
            self.screen = GOTO_SCREEN.get(control.action, "lesson")
            if control.group is not None and not control.toggle:
                self._selected[control.group] = control.value
            self._hover_id = None
        elif control.group is not None:
            if control.toggle:
                self._selected[control.group] = not self._selected[control.group]
            else:
                self._selected[control.group] = control.value
        return [control.action]

    def _go_home(self) -> None:
        self.screen = "desktop"
        self.menu.reset()
        self._hover_id = None

    def hover(self, pointer: PointerSample | None) -> str | None:
        """Update and return the id of the control under the pointer (None if lost or outside)."""
        if pointer is None or not pointer.visible or pointer.board_xy is None:
            self._hover_id = None
        else:
            control = self._control_at(pointer.board_xy)
            self._hover_id = control.id if control is not None else None
        return self._hover_id

    # ------------------------------------------------------------------ drawing
    _qt: object | None = None  # the PyQt6 painter, created on first use

    def draw(self, frame: NDArray[np.uint8], pointer: PointerSample | None) -> None:
        """Draw the current screen on ``frame`` with PyQt6 (see ``qt_render.py``)."""
        from .qt_render import QtUIRenderer  # imported here: qt_render imports this module

        if self._qt is None:
            self._qt = QtUIRenderer()
        self._qt.draw(self, frame, pointer)  # type: ignore[attr-defined]

    def _draw_opencv(self, frame: NDArray[np.uint8], pointer: PointerSample | None) -> None:
        """The first version of the drawing, with OpenCV only (kept for the tests and as a reference)."""
        self.hover(pointer)
        theme, ctx = self.theme, self.ctx
        if self.screen == "desktop":
            if self._wallpaper is None:
                self._wallpaper = make_wallpaper(self.board, theme)
            blit(frame, self._wallpaper, 0, 0)
            self._draw_taskbar(frame)
            pressed = self._pressed_id if self._pressed_active() else None
            draw_desktop_icons(frame, self.icons, ctx, theme, self._hover_id, pressed)
        else:
            if self.screen in (
                "draw",
                "settings",
                "documents",
            ):  # nothing moves behind the buttons: drawn once, then copied
                if self.screen not in self._static:
                    backdrop = self._background.copy()
                    self._draw_window(backdrop)
                    self._static[self.screen] = backdrop
                blit(frame, self._static[self.screen], 0, 0)
            else:
                self._draw_window(
                    frame
                )  # the content (image, lesson page) is already in the frame
        for control in self.controls_for(self.screen):
            if control.kind != "icon":
                self._draw_control(frame, control)
        if self.screen == "settings":
            self.menu.hover(pointer)
            self.menu.draw(frame)
        elif self.screen == "documents":
            self._draw_documents_extras(frame)

    def _pressed_active(self) -> bool:
        return self._pressed_id is not None and self._clock() < self._pressed_until

    def _bar(self, frame: NDArray[np.uint8], rect: Rect) -> None:
        fill_rect(
            frame,
            rect.x,
            rect.y,
            rect.w,
            rect.h,
            self.theme.bar,
            alpha=self.theme.bar_alpha,
        )

    def _draw_taskbar(self, frame: NDArray[np.uint8]) -> None:
        ctx = self.ctx
        top = ctx.by(662)
        self._bar(frame, Rect(0, top, ctx.w, ctx.h - top))
        fill_rect(frame, 0, top - 2, ctx.w, 2, self.theme.accent, alpha=0.4)

    def _draw_window(self, frame: NDArray[np.uint8]) -> None:
        """Title bar, then what is specific to the screen (palette, strip of thumbnails, toolbar)."""
        theme, ctx = self.theme, self.ctx
        bar_h = ctx.ty(64)
        self._bar(frame, Rect(0, 0, ctx.w, bar_h))
        fill_rect(frame, 0, bar_h, ctx.w, 2, theme.accent, alpha=0.5)
        title = self._titles.get(self.screen) or DEFAULT_TITLES.get(self.screen, "")
        draw_text(frame, title, (ctx.lx(24), ctx.ty(18)), 1.2 * ctx.s, theme.text, 2)
        radius = max(2, ctx.px(18))
        if self.screen == "draw":
            panel = ctx.rect_lt(16, 82, 168, 624)
            draw_rounded_rect(
                frame,
                panel.x,
                panel.y,
                panel.w,
                panel.h,
                radius,
                theme.panel,
                theme.outline_normal,
                2,
            )
            draw_text(
                frame,
                "Colors",
                (ctx.lx(100), ctx.ty(104)),
                0.8 * ctx.s,
                theme.text_dim,
                1,
                "center",
            )
            draw_text(
                frame,
                "Thickness",
                (ctx.lx(100), ctx.ty(370)),
                0.8 * ctx.s,
                theme.text_dim,
                1,
                "center",
            )
            area = self.content_area
            draw_rounded_rect(
                frame,
                area.x,
                area.y,
                area.w,
                area.h,
                radius,
                theme.canvas,
                theme.outline_normal,
                2,
            )
            step = ctx.px(40)
            for gx in range(
                area.x + step, area.x + area.w - 6, step
            ):  # faint squared paper
                fill_rect(
                    frame, gx, area.y + 6, 1, area.h - 12, theme.grid, alpha=1.0
                )
            for gy in range(area.y + step, area.y + area.h - 6, step):
                fill_rect(
                    frame, area.x + 6, gy, area.w - 12, 1, theme.grid, alpha=1.0
                )
        elif self.screen in ("images", "lesson", "documents"):
            left = ctx.lx(196) if self.screen == "images" else 0
            bottom = ctx.by(634)
            self._bar(frame, Rect(left, bottom, ctx.w - left, ctx.h - bottom))
            fill_rect(frame, left, bottom - 2, ctx.w - left, 2, theme.accent, alpha=0.5)
            if self.screen == "images":
                self._bar(frame, Rect(0, bar_h + 2, left, bottom - bar_h - 2))
            if (
                self.screen != "documents"
            ):  # the Documents readouts change, so they are not in the cached backdrop
                self._draw_readouts(frame)

    def _draw_readouts(self, frame: NDArray[np.uint8]) -> None:
        """Page number (lesson) or zoom level (images), written in the toolbar."""
        ctx, theme = self.ctx, self.theme
        if self.screen == "lesson" and self._lesson_page is not None:
            index, count = self._lesson_page
            draw_text(
                frame,
                f"{index + 1} / {count}",
                (ctx.lx(390), ctx.by(678)),
                1.0 * ctx.s,
                theme.text,
                2,
                "center",
            )
        if self.screen == "images" and self._zoom is not None:
            draw_text(
                frame,
                f"{self._zoom:.2f}x",
                (ctx.lx(880), ctx.by(678)),
                1.0 * ctx.s,
                theme.text_dim,
                2,
                "center",
            )

    def _draw_documents_extras(self, frame: NDArray[np.uint8]) -> None:
        """The page number when there are several pages, or a short message when there is no lesson."""
        ctx, theme = self.ctx, self.theme
        if not self._documents:
            area = self.content_area
            centre = (area.x + area.w // 2, area.y + area.h // 2)
            draw_text(
                frame,
                "No lessons yet",
                centre,
                1.2 * ctx.s,
                theme.text_dim,
                2,
                "center",
            )
        elif len(self._documents) > CARDS_PER_PAGE:
            pages = (len(self._documents) - 1) // CARDS_PER_PAGE + 1
            label = f"{self._docs_page + 1} / {pages}"
            draw_text(
                frame,
                label,
                (ctx.lx(640), ctx.by(678)),
                1.0 * ctx.s,
                theme.text,
                2,
                "center",
            )

    def _draw_control(self, frame: NDArray[np.uint8], control: Control) -> None:
        theme, s = self.theme, self.ctx.s
        hover = control.id == self._hover_id
        pressed = control.id == self._pressed_id and self._pressed_active()
        selected = self._is_selected(control)
        if control.kind == "swatch":
            assert control.color is not None
            draw_swatch(
                frame,
                control.rect,
                control.color,
                theme,
                s,
                hover=hover,
                selected=selected,
            )
        elif control.kind == "stroke":
            draw_stroke(
                frame,
                control.rect,
                control.thickness,
                theme,
                s,
                hover=hover,
                selected=selected,
            )
        elif control.kind == "card":
            draw_card(
                frame,
                control.rect,
                control.label,
                control.subtitle,
                theme,
                s,
                hover=hover,
                pressed=pressed,
                selected=selected,
            )
        elif control.kind == "thumb":
            index = int(control.value or 0)
            thumb = self._thumbnails[index]
            blit(frame, thumb, control.rect.x, control.rect.y)
            ring = theme.accent if selected else (200, 180, 160)
            draw_rounded_rect(
                frame,
                control.rect.x,
                control.rect.y,
                control.rect.w,
                control.rect.h,
                3,
                None,
                ring,
                max(1, round((3 if selected else 1) * s)),
            )
        else:  # "pill"
            draw_pill(
                frame,
                control.rect,
                control.label,
                theme,
                s,
                hover=hover,
                pressed=pressed,
                selected=selected,
                disabled=self._is_disabled(control),
                scale=0.8 if control.rect.h < self.ctx.px(44) else 0.9,
                arrow=control.arrow,
            )
