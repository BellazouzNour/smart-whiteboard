"""Drawing of the interface controls: pill buttons, color swatches, thickness buttons, lesson cards."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.drawing import (
    Color,
    draw_disk,
    draw_ring,
    draw_rounded_rect,
    draw_text,
    text_size,
)
from whiteboard.common.types import Rect

from .icons import draw_arrow, draw_icon
from .theme import Theme


def draw_pill(
    frame: NDArray[np.uint8],
    rect: Rect,
    label: str,
    theme: Theme,
    s: float,
    *,
    hover: bool = False,
    pressed: bool = False,
    selected: bool = False,
    disabled: bool = False,
    scale: float = 0.9,
    arrow: str | None = None,
) -> None:
    """A rounded button with a label. The state decides the colors (disabled > pressed > selected > hover)."""
    if disabled:
        fill, outline, text = (
            theme.fill_disabled,
            theme.fill_disabled,
            theme.text_disabled,
        )
    elif pressed:
        fill, outline, text = theme.fill_pressed, theme.outline_pressed, theme.text
    elif selected:
        fill, outline, text = theme.fill_hover, theme.accent, theme.text
    elif hover:
        fill, outline, text = theme.fill_hover, theme.outline_hover, theme.text
    else:
        fill, outline, text = theme.fill_normal, theme.outline_normal, theme.text
    radius = max(2, round(theme.radius * s))
    if not disabled:  # soft shadow
        draw_rounded_rect(
            frame,
            rect.x + 1,
            rect.y + max(2, round(4 * s)),
            rect.w,
            rect.h,
            radius,
            (0, 0, 0),
            alpha=0.2,
        )
    draw_rounded_rect(
        frame,
        rect.x,
        rect.y,
        rect.w,
        rect.h,
        radius,
        fill,
        outline,
        max(1, round(2 * s)),
    )
    cx, cy = rect.x + rect.w // 2, rect.y + rect.h // 2
    if arrow is None:
        draw_text(frame, label, (cx, cy), scale * s, text, 2, "center")
    else:  # arrow on the outer side, label shifted towards the inside
        size = max(3, round(9 * s))
        offset = round(rect.w * 0.3)
        draw_arrow(
            frame,
            cx - offset if arrow == "left" else cx + offset,
            cy,
            size,
            arrow,
            text,
        )
        draw_text(
            frame,
            label,
            (cx + (round(size * 0.8) if arrow == "left" else -round(size * 0.8)), cy),
            scale * s,
            text,
            2,
            "center",
        )


def draw_swatch(
    frame: NDArray[np.uint8],
    rect: Rect,
    color: Color,
    theme: Theme,
    s: float,
    *,
    hover: bool = False,
    selected: bool = False,
) -> None:
    """A round color sample; the selected one has an accent ring."""
    cx, cy, r = rect.x + rect.w // 2, rect.y + rect.h // 2, rect.w // 2
    draw_disk(frame, cx, cy, r + 1, (170, 140, 110))
    draw_disk(frame, cx, cy, r - 1, color)
    if selected:
        draw_ring(
            frame, cx, cy, r + max(4, round(9 * s)), max(2, round(4 * s)), theme.accent
        )
    elif hover:
        draw_ring(
            frame,
            cx,
            cy,
            r + max(3, round(6 * s)),
            max(2, round(3 * s)),
            theme.text_dim,
        )


def draw_stroke(
    frame: NDArray[np.uint8],
    rect: Rect,
    thickness: int,
    theme: Theme,
    s: float,
    *,
    hover: bool = False,
    selected: bool = False,
) -> None:
    """A button showing a line of the given thickness (in design pixels)."""
    pill_label = ""
    draw_pill(frame, rect, pill_label, theme, s, hover=hover, selected=selected)
    bar_h = max(2, round(thickness * s))
    bar_w = round(rect.w * 0.62)
    draw_rounded_rect(
        frame,
        rect.x + (rect.w - bar_w) // 2,
        rect.y + (rect.h - bar_h) // 2,
        bar_w,
        bar_h,
        bar_h / 2,
        theme.text,
    )


def fit_text(text: str, max_width: int, scale: float, thickness: int = 2) -> str:
    """Shorten ``text`` with "..." so that it is at most ``max_width`` pixels wide (unchanged if it fits)."""
    if text_size(text, scale, thickness)[0] <= max_width:
        return text
    while (
        len(text) > 1
        and text_size(text.rstrip() + "...", scale, thickness)[0] > max_width
    ):
        text = text[:-1]
    return text.rstrip() + "..."


def draw_card(
    frame: NDArray[np.uint8],
    rect: Rect,
    title: str,
    subtitle: str,
    theme: Theme,
    s: float,
    *,
    hover: bool = False,
    pressed: bool = False,
    selected: bool = False,
) -> None:
    """A lesson card: a book icon on the left, the title and a second line (for example the number of pages)."""
    if pressed:
        fill, outline = theme.fill_pressed, theme.outline_pressed
    elif selected or hover:
        fill, outline = (
            theme.fill_hover,
            theme.accent if selected else theme.outline_hover,
        )
    else:
        fill, outline = theme.fill_normal, theme.outline_normal
    radius = max(3, round(16 * s))
    draw_rounded_rect(
        frame,
        rect.x + 1,
        rect.y + max(2, round(5 * s)),
        rect.w,
        rect.h,
        radius,
        (0, 0, 0),
        alpha=0.22,
    )
    draw_rounded_rect(
        frame,
        rect.x,
        rect.y,
        rect.w,
        rect.h,
        radius,
        fill,
        outline,
        max(1, round(2 * s)),
    )
    cy = rect.y + rect.h // 2
    draw_icon(frame, "lesson", rect.x + round(62 * s), cy, 0.8 * s)
    text_x, text_w = rect.x + round(126 * s), rect.w - round(126 * s) - round(16 * s)
    title_scale, sub_scale = 1.0 * s, 0.8 * s
    draw_text(
        frame,
        fit_text(title, text_w, title_scale),
        (text_x, cy - round(30 * s)),
        title_scale,
        theme.text,
        2,
    )
    if subtitle:
        draw_text(
            frame,
            fit_text(subtitle, text_w, sub_scale, 1),
            (text_x, cy + round(14 * s)),
            sub_scale,
            theme.text_dim,
            1,
        )
