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
    """Colors (BGR) and small sizes. A light palette: mostly white with soft blue accents."""

    bar: Color = (252, 243, 232)  # title bar, taskbar, toolbar (very light blue)
    bar_alpha: float = 0.95
    panel: Color = (253, 249, 245)
    canvas: Color = (255, 255, 255)  # drawing area: white like a real board
    bg_top: Color = (255, 252, 250)  # background of the application windows
    bg_bottom: Color = (252, 240, 228)
    wall_top: Color = (255, 255, 255)  # desktop wallpaper
    wall_bottom: Color = (250, 232, 214)
    wall_glow: Color = (252, 226, 196)
    watermark: Color = (205, 175, 150)
    fill_normal: Color = (253, 244, 235)
    fill_hover: Color = (250, 220, 190)
    fill_pressed: Color = (190, 232, 180)
    fill_disabled: Color = (243, 240, 238)
    outline_normal: Color = (225, 190, 155)
    outline_hover: Color = (220, 120, 40)
    outline_pressed: Color = (90, 160, 60)
    accent: Color = (210, 100, 30)  # strong blue
    text: Color = (80, 45, 25)  # dark navy: readable on white
    text_dim: Color = (135, 110, 95)
    text_disabled: Color = (190, 175, 165)
    grid: Color = (245, 235, 225)  # squared paper lines of the drawing area
    label_outline: Color = (255, 255, 255)  # halo behind the desktop icon names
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
