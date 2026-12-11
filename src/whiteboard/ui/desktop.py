"""The desktop: wallpaper and icons laid out like on a computer (subsystem 08)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.drawing import draw_rounded_rect, draw_text, vertical_gradient
from whiteboard.common.types import BoardSpec, Rect

from .icons import draw_icon
from .theme import LayoutCtx, Theme

ICONS_PER_COLUMN = 4


@dataclass(frozen=True)
class DesktopIcon:
    """An icon of the desktop. With ``action=None`` it is only decoration: clicking does nothing."""

    id: str
    label: str
    action: str | None = None


def default_icons() -> list[DesktopIcon]:
    """The applications and the options, plus a decorative icon (the trash) to look like a real desktop."""
    return [
        DesktopIcon("draw", "Draw", "goto:draw"),
        DesktopIcon("images", "Images", "goto:image"),
        DesktopIcon("lesson", "Lesson", "goto:lesson"),
        DesktopIcon("settings", "Settings", "goto:settings"),
        DesktopIcon("documents", "Documents", "goto:documents"),
        DesktopIcon("trash", "Trash"),
    ]


def icon_center(ctx: LayoutCtx, index: int) -> tuple[int, int]:
    """Center of the ``index``-th icon: columns of four, filled from the top left."""
    column, row = divmod(index, ICONS_PER_COLUMN)
    return ctx.lx(90 + column * 150), ctx.ty(100 + row * 140)


def icon_rect(ctx: LayoutCtx, index: int) -> Rect:
    """Clickable area of the icon (the picture and its name)."""
    cx, cy = icon_center(ctx, index)
    return Rect(cx - ctx.px(62), cy - ctx.px(56), ctx.px(124), ctx.px(128))


def make_wallpaper(board: BoardSpec, theme: Theme) -> NDArray[np.uint8]:
    """A dark gradient with two soft glows, computed once."""
    ctx = LayoutCtx(board)
    frame = vertical_gradient(
        board.width, board.height, theme.wall_top, theme.wall_bottom
    )
    yy, xx = np.mgrid[0 : board.height, 0 : board.width].astype(np.float32)
    out = frame.astype(np.float32)
    for cx, cy, radius, strength in ((0.75, 0.45, 330, 0.38), (0.88, 0.72, 200, 0.3)):
        dist = np.hypot(xx - cx * board.width, yy - cy * board.height)
        glow = (
            np.clip(1.0 - dist / (radius * ctx.s), 0.0, 1.0) ** 2 * strength
        )  # 1 at the center, 0 at the edge
        out = (
            out * (1.0 - glow[:, :, None])
            + np.array(theme.wall_glow, dtype=np.float32) * glow[:, :, None]
        )
    frame = np.rint(out).astype(np.uint8)
    return frame


def draw_desktop_icons(
    frame: NDArray[np.uint8],
    icons: list[DesktopIcon],
    ctx: LayoutCtx,
    theme: Theme,
    hover_id: str | None,
    pressed_id: str | None,
) -> None:
    """Draw every icon with its name; the hovered one gets a translucent highlight, like on a computer."""
    for i, icon in enumerate(icons):
        cx, cy = icon_center(ctx, i)
        if icon.id in (hover_id, pressed_id):
            area = icon_rect(ctx, i)
            draw_rounded_rect(
                frame,
                area.x,
                area.y,
                area.w,
                area.h,
                max(4, ctx.px(10)),
                theme.fill_hover,
                theme.outline_hover,
                1,
                alpha=0.9 if icon.id == pressed_id else 0.7,
            )
        else:  # a light tile behind each icon, so white icons stay visible on a white wall
            area = icon_rect(ctx, i)
            draw_rounded_rect(
                frame,
                area.x,
                area.y,
                area.w,
                area.h,
                max(4, ctx.px(10)),
                theme.fill_normal,
                theme.outline_normal,
                1,
                alpha=0.85,
            )
        draw_icon(frame, icon.id, cx, cy, ctx.s)
        label_xy = (cx, cy + ctx.px(62))
        draw_text(
            frame,
            icon.label,
            (label_xy[0] + 1, label_xy[1] + 2),
            0.8 * ctx.s,
            theme.label_outline,
            3,
            "center",
        )  # soft outline for readability
        draw_text(frame, icon.label, label_xy, 0.8 * ctx.s, theme.text, 2, "center")
