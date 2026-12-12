"""The controls (buttons) of each screen, and the free area left for the content (subsystem 08).

Every screen is described as data: a list of ``Control`` placed with ``LayoutCtx``. Clicking a
control returns its ``action`` (a text the application reads); the application never has to know
where the buttons are.
"""

from __future__ import annotations

from dataclasses import dataclass

from whiteboard.common.drawing import Color
from whiteboard.common.types import Rect

from .desktop import DesktopIcon, icon_rect
from .theme import LayoutCtx

SCREENS = ("desktop", "draw", "images", "lesson", "documents", "settings")
MAX_THUMBNAILS = 5
CARDS_PER_PAGE = (
    9  # lesson cards on one page of the Documents window (3 columns x 3 rows)
)
PAGE_PREVIOUS, PAGE_NEXT = (
    "documents:page_previous",
    "documents:page_next",
)  # handled inside ui, never returned

COLORS: tuple[tuple[str, Color], ...] = (
    ("white", (255, 255, 255)),
    ("red", (70, 70, 235)),
    ("blue", (235, 150, 60)),
    ("green", (90, 190, 90)),
    ("yellow", (60, 220, 240)),
    ("orange", (60, 150, 245)),
)
STROKES: tuple[tuple[str, int], ...] = (("thin", 3), ("medium", 8), ("thick", 14))
TOOLS: tuple[str, ...] = ("pen", "rect", "ellipse", "triangle", "line", "arrow", "text")  # like the tools of Paint
TOOLBAR_HEIGHT = 56  # strip of tools above the canvas of the Draw window (base 720 px)


@dataclass(frozen=True)
class Control:
    """One clickable thing. ``kind`` is "pill", "swatch", "stroke", "tool", "thumb", "card" or "icon"."""

    id: str
    rect: Rect
    kind: str
    label: str = ""
    action: str | None = None
    group: str | None = None  # selection group: "color", "stroke", "image" or "pen"
    value: str | None = None  # value stored in the group when this control is clicked
    color: Color | None = None
    thickness: int = 0
    arrow: str | None = None  # "left" / "right": small triangle in the button
    toggle: bool = False  # an on / off switch (the group holds a bool)
    subtitle: str = ""  # second line of a card


@dataclass(frozen=True)
class DocumentCard:
    """What the Documents window shows for one lesson."""

    title: str
    subtitle: str = ""


def title_bar_controls(ctx: LayoutCtx) -> list[Control]:
    """Home and Reset, in the top right corner of every application window."""
    return [
        Control("home", ctx.rect_rt(990, 10, 130, 44), "pill", "Home", "menu:home"),
        Control("reset", ctx.rect_rt(1130, 10, 130, 44), "pill", "Reset", "app:reset"),
    ]


def desktop_controls(ctx: LayoutCtx, icons: list[DesktopIcon]) -> list[Control]:
    """The icons, and the taskbar buttons at the bottom."""
    controls = [
        Control(icon.id, icon_rect(ctx, i), "icon", icon.label, icon.action)
        for i, icon in enumerate(icons)
    ]
    controls.append(
        Control("home", ctx.rect_lb(12, 672, 130, 40), "pill", "Home", "menu:home")
    )
    controls.append(
        Control("reset", ctx.rect_rb(1138, 672, 130, 40), "pill", "Reset", "app:reset")
    )
    return controls


def draw_controls(ctx: LayoutCtx) -> list[Control]:
    """Draw window: colors, thickness, undo and clear, all visible next to the canvas."""
    controls = title_bar_controls(ctx)
    for i, (name, color) in enumerate(COLORS):
        cx, cy = 58 + (i % 2) * 84, 160 + (i // 2) * 64
        controls.append(
            Control(
                f"color_{name}",
                ctx.rect_lt(cx - 24, cy - 24, 48, 48),
                "swatch",
                name,
                f"pen:{name}",
                "color",
                name,
                color,
            )
        )
    for i, (name, thickness) in enumerate(STROKES):
        controls.append(
            Control(
                f"stroke_{name}",
                ctx.rect_lt(30, 392 + i * 58, 140, 46),
                "stroke",
                name,
                f"pen:{name}",
                "stroke",
                name,
                None,
                thickness,
            )
        )
    for i, name in enumerate(TOOLS):  # the tools: freehand pen, shapes, text (the shape is drawn on the canvas)
        controls.append(
            Control(
                f"tool_{name}",
                ctx.rect_lt(214 + i * 58, 88, 50, 44),
                "tool",
                name,
                f"tool:{name}",
                "tool",
                name,
            )
        )
    controls.append(
        Control("fill", ctx.rect_lt(634, 88, 100, 44), "pill", "Fill", "tool:fill", "fill", toggle=True)
    )
    controls.append(Control("delete", ctx.rect_lt(746, 88, 120, 44), "pill", "Delete", "draw:delete"))
    controls.append(
        Control("undo", ctx.rect_lt(30, 576, 140, 48), "pill", "Undo", "draw:undo")
    )
    controls.append(
        Control("clear", ctx.rect_lt(30, 636, 140, 52), "pill", "Clear", "draw:clear")
    )
    return controls


def images_controls(ctx: LayoutCtx, thumbnails: int) -> list[Control]:
    """Images window: the strip of thumbnails and the zoom buttons."""
    controls = title_bar_controls(ctx)
    for i in range(min(thumbnails, MAX_THUMBNAILS)):
        controls.append(
            Control(
                f"thumb_{i}",
                ctx.rect_lt(18, 92 + i * 118, 160, 90),
                "thumb",
                "",
                f"image:select:{i}",
                "image",
                str(i),
            )
        )
    controls.append(
        Control(
            "zoom_out", ctx.rect_lb(240, 652, 140, 52), "pill", "Zoom -", "zoom:out"
        )
    )
    controls.append(
        Control("zoom_in", ctx.rect_lb(394, 652, 140, 52), "pill", "Zoom +", "zoom:in")
    )
    controls.append(
        Control(
            "zoom_reset",
            ctx.rect_lb(548, 652, 200, 52),
            "pill",
            "Original",
            "zoom:reset",
        )
    )
    return controls


def lesson_controls(ctx: LayoutCtx, show_pen: bool) -> list[Control]:
    """Lesson window: previous / next page, zoom, and (when the drawing is ready) the pen."""
    controls = title_bar_controls(ctx)
    controls.append(
        Control(
            "previous",
            ctx.rect_lb(30, 652, 190, 52),
            "pill",
            "Previous",
            "lesson:previous",
            arrow="left",
        )
    )
    controls.append(
        Control(
            "next",
            ctx.rect_lb(460, 652, 190, 52),
            "pill",
            "Next",
            "lesson:next",
            arrow="right",
        )
    )
    controls.append(
        Control(
            "zoom_out", ctx.rect_rb(800, 652, 120, 52), "pill", "Zoom -", "zoom:out"
        )
    )
    controls.append(
        Control("zoom_in", ctx.rect_rb(934, 652, 120, 52), "pill", "Zoom +", "zoom:in")
    )
    if show_pen:
        controls.append(
            Control(
                "pen",
                ctx.rect_rb(1068, 652, 180, 52),
                "pill",
                "Pen",
                "pen:toggle",
                "pen",
                toggle=True,
            )
        )
    return controls


def documents_controls(
    ctx: LayoutCtx, cards: list[DocumentCard], page: int
) -> list[Control]:
    """Documents window: one card per lesson (nine per page), the Import button and, if needed, paging buttons."""
    controls = title_bar_controls(ctx)
    first = page * CARDS_PER_PAGE
    for k, card in enumerate(cards[first : first + CARDS_PER_PAGE]):
        column, row = k % 3, k // 3
        index = first + k
        rect = ctx.rect_lt(60 + column * 400, 110 + row * 170, 360, 150)
        controls.append(
            Control(
                f"doc_{index}",
                rect,
                "card",
                card.title,
                f"lesson:open:{index}",
                "document",
                str(index),
                subtitle=card.subtitle,
            )
        )
    controls.append(
        Control(
            "import",
            ctx.rect_lb(30, 652, 190, 52),
            "pill",
            "Import",
            "documents:import",
        )
    )
    if len(cards) > CARDS_PER_PAGE:
        controls.append(
            Control(
                "docs_previous",
                ctx.rect_rb(874, 652, 180, 52),
                "pill",
                "Previous",
                PAGE_PREVIOUS,
                arrow="left",
            )
        )
        controls.append(
            Control(
                "docs_next",
                ctx.rect_rb(1068, 652, 180, 52),
                "pill",
                "Next",
                PAGE_NEXT,
                arrow="right",
            )
        )
    return controls


def content_area(screen: str, ctx: LayoutCtx) -> Rect:
    """The part of the board left free for the content (canvas, image, lesson page)."""
    top, bottom_bar = ctx.ty(68), ctx.by(634)
    if screen == "draw":
        left, top = ctx.lx(200), ctx.ty(82 + TOOLBAR_HEIGHT + 8)  # under the strip of tools
        return Rect(left, top, ctx.w - left - ctx.px(16), ctx.h - top - ctx.px(14))
    if screen == "images":
        left = ctx.lx(196)
        return Rect(left, top, ctx.w - left, bottom_bar - top)
    if screen in ("lesson", "documents"):
        return Rect(0, top, ctx.w, bottom_bar - top)
    if screen == "settings":
        return Rect(0, top, ctx.w, ctx.h - top)
    return Rect(0, 0, ctx.w, ctx.by(662))  # desktop: everything above the taskbar
