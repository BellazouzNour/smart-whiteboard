"""Colors, sizes and layout helpers of the desktop-style interface (subsystem 08).

Every position in the code is written for a 1280 x 720 board ("design units") and then
converted to the real board size by ``LayoutCtx``, so the same layout works on other sizes.
"""

from __future__ import annotations

from dataclasses import dataclass

from whiteboard.common.drawing import Color
from whiteboard.common.types import BoardSpec, Rect

DESIGN_W, DESIGN_H = 1280, 720


@dataclass(frozen=True)
class Theme:
    """Colors (BGR) and small sizes. A dark navy and blue palette: readable from far away."""

    bar: Color = (20, 14, 10)  # title bar, taskbar, toolbar
    bar_alpha: float = 0.9
    panel: Color = (30, 22, 16)
    canvas: Color = (30, 24, 20)
    bg_top: Color = (52, 36, 24)  # background of the application windows
    bg_bottom: Color = (24, 16, 10)
    wall_top: Color = (70, 46, 28)  # desktop wallpaper
    wall_bottom: Color = (30, 20, 12)
    wall_glow: Color = (140, 100, 62)
    watermark: Color = (205, 185, 160)
    fill_normal: Color = (84, 62, 44)
    fill_hover: Color = (160, 112, 52)
    fill_pressed: Color = (86, 170, 70)
    fill_disabled: Color = (52, 44, 38)
    outline_normal: Color = (130, 104, 78)
    outline_hover: Color = (240, 200, 120)
    outline_pressed: Color = (170, 235, 150)
    accent: Color = (240, 200, 120)
    text: Color = (255, 255, 255)
    text_dim: Color = (190, 190, 190)
    text_disabled: Color = (120, 112, 104)
    radius: int = 12  # corner radius of the buttons (design units)
    hit_margin: int = 4  # a click this close to a button still hits it (design units)
    press_seconds: float = 0.25  # how long the "pressed" color stays

    def __post_init__(self) -> None:
        if self.radius < 0 or self.hit_margin < 0 or self.press_seconds < 0:
            raise ValueError("radius, hit_margin and press_seconds must be >= 0")


class LayoutCtx:
    """Convert design coordinates (1280 x 720) to the real board.

    Sizes are multiplied by ``s = min(width / 1280, height / 720)``. A position can be anchored
    to the left / top of the board (``lx``, ``ty``) or to its right / bottom (``rx``, ``by``),
    so bars stay at the edges whatever the board size.
    """

    def __init__(self, board: BoardSpec) -> None:
        self.w, self.h = board.width, board.height
        self.s = min(self.w / DESIGN_W, self.h / DESIGN_H)

    def px(self, v: float) -> int:
        """A size in design units, in pixels (at least 1)."""
        return max(1, round(v * self.s))

    def lx(self, x: float) -> int:
        return round(x * self.s)

    def ty(self, y: float) -> int:
        return round(y * self.s)

    def rx(self, x: float) -> int:
        return self.w - round((DESIGN_W - x) * self.s)

    def by(self, y: float) -> int:
        return self.h - round((DESIGN_H - y) * self.s)

    def rect_lt(self, x: float, y: float, w: float, h: float) -> Rect:
        return Rect(self.lx(x), self.ty(y), self.px(w), self.px(h))

    def rect_rt(self, x: float, y: float, w: float, h: float) -> Rect:
        return Rect(self.rx(x), self.ty(y), self.px(w), self.px(h))

    def rect_lb(self, x: float, y: float, w: float, h: float) -> Rect:
        return Rect(self.lx(x), self.by(y), self.px(w), self.px(h))

    def rect_rb(self, x: float, y: float, w: float, h: float) -> Rect:
        return Rect(self.rx(x), self.by(y), self.px(w), self.px(h))
