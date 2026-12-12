"""Rectangle filling and image pasting shared by the subsystems (NumPy only)."""

from .blit import Color, blit, clip_box, draw_rect_outline, fill_rect

__all__ = ["Color", "blit", "clip_box", "draw_rect_outline", "fill_rect"]