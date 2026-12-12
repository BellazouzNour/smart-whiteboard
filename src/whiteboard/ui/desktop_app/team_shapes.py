"""Rounded boxes of the interface, drawn with the project's NumPy primitive.

``common.drawing.draw_rounded_rect`` computes the pixels; Qt only displays the result.
"""
from __future__ import annotations

import numpy as np
from PyQt6.QtCore import QPointF, QRectF
from PyQt6.QtGui import QColor, QImage, QPainter

from whiteboard.common.drawing import draw_rounded_rect


def _bgr(color: str) -> tuple[int, int, int]:
    c = QColor(color)
    return c.blue(), c.green(), c.red()


def rounded_box(p: QPainter, r: QRectF, radius: float, fill: str | None,
                outline: str | None, thickness: int = 1) -> None:
    """Draw a rounded rectangle in ``r``; outside the shape stays transparent."""
    ratio = p.device().devicePixelRatioF()  # sharp on high resolution screens
    w, h = round(r.width() * ratio), round(r.height() * ratio)
    if w <= 0 or h <= 0:
        return
    rad, line = radius * ratio, max(1, round(thickness * ratio))
    color = np.empty((h, w, 3), np.uint8)
    color[:] = _bgr(fill or outline or "#000000")
    if outline:
        draw_rounded_rect(color, 0, 0, w, h, rad, outline=_bgr(outline), thickness=line)
    cover = np.zeros((h, w, 3), np.uint8)  # white shape on black = opacity of each pixel
    white = (255, 255, 255)
    draw_rounded_rect(cover, 0, 0, w, h, rad, fill=white if fill else None,
                      outline=None if fill else white, thickness=line)
    bgra = np.ascontiguousarray(np.dstack((color, cover[..., 0])))
    image = QImage(bgra.data, w, h, 4 * w, QImage.Format.Format_ARGB32).copy()
    image.setDevicePixelRatio(ratio)
    p.drawImage(QPointF(r.left(), r.top()), image)
