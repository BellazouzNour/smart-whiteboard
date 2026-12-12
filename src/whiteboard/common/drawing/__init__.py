"""Drawing tools shared by rendering (07), ui (08) and content (09).

They live in ``common`` because subsystems 01 to 09 may only depend on ``common``
(see docs/ARCHITECTURE.md, section 5). Everything is written with NumPy, except text
(see text.py).
"""

from .blit import Color, blit, clip_box, draw_rect_outline, fill_rect
from .rounded import draw_rounded_rect, vertical_gradient
from .shapes import draw_disk, draw_ring
from .text import draw_text, text_size

__all__ = [
    "Color",
    "blit",
    "clip_box",
    "draw_disk",
    "draw_rect_outline",
    "draw_ring",
    "draw_rounded_rect",
    "draw_text",
    "fill_rect",
    "text_size",
    "vertical_gradient",
]
