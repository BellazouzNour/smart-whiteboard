"""Rendering subsystem: compose the interface image and display it (see docs/subsystems/07_rendering.md).

The low-level drawing tools (blit, fill_rect, draw_text, ...) live in ``whiteboard.common.drawing``
so that ui (08) and content (09) can use them without importing this package. They are
re-exported here for convenience.
"""

from whiteboard.common.drawing import (
    blit,
    draw_disk,
    draw_rect_outline,
    draw_ring,
    draw_text,
    fill_rect,
    text_size,
)

from .renderer import RenderConfig, Renderer, Scene, draw_pointer

__all__ = [
    "RenderConfig",
    "Renderer",
    "Scene",
    "blit",
    "draw_disk",
    "draw_pointer",
    "draw_rect_outline",
    "draw_ring",
    "draw_text",
    "fill_rect",
    "text_size",
]
