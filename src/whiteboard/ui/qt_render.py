"""PyQt6 painter for the interface (subsystem 08, every screen).

The logic does not change: ``UIManager`` still knows the controls, the hover and the selection,
and still returns the same actions. Only the *drawing* is different: instead of ``cv2.putText``,
``cv2.line``... we paint with ``QPainter`` on the same NumPy frame (BGR, shared memory), which gives
smooth fonts (accents included), anti-aliased shapes, gradients and soft shadows.

Usage::

    QtUIRenderer().draw(ui, frame, pointer)   # same job as ``ui.draw(frame, pointer)``

Screens: desktop, draw, images, lesson, documents, settings. (The *content* of the images and
lesson windows, i.e. the picture or the lesson page, comes from ``content`` and is already in the
frame: this painter only draws the interface around it.)
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)

from whiteboard.common.types import PointerSample, Rect

from .desktop import icon_rect, make_wallpaper
from .manager import CARDS_PER_PAGE, DEFAULT_TITLES, UIManager
from .screens import TOOLBAR_HEIGHT, Control

FONT_FAMILIES = ["Segoe UI", "Inter", "DM Sans", "Helvetica Neue", "Arial", "Sans Serif"]
_app: QGuiApplication | None = None


def _ensure_app() -> None:
    """Qt needs one application object, even to paint on an image."""
    global _app
    if QGuiApplication.instance() is None:
        from PyQt6.QtWidgets import QApplication  # a QApplication also lets us open windows

        _app = QApplication([])


def qcolor(bgr: tuple[int, int, int], alpha: float = 1.0) -> QColor:
    """OpenCV colors are BGR, Qt colors are RGB."""
    return QColor(int(bgr[2]), int(bgr[1]), int(bgr[0]), round(255 * alpha))


def make_font(px: float, bold: bool = True) -> QFont:
    font = QFont()
    font.setFamilies(FONT_FAMILIES)
    font.setPixelSize(max(6, round(px)))
    font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
    return font


class Canvas:
    """A QPainter that draws on a QImage, then copies the result back into the NumPy frame.

    (PyQt may copy a buffer instead of sharing it, so we do not rely on shared memory: the
    frame is copied in at the start and copied back in ``end``. That is one memcpy of the frame.)
    """

    def __init__(self, frame: NDArray[np.uint8]) -> None:
        _ensure_app()
        if frame.ndim != 3 or frame.shape[2] != 3 or frame.dtype != np.uint8:
            raise ValueError("the frame must be a (H, W, 3) uint8 array")
        h, w = frame.shape[:2]
        self._frame = frame
        self.image = QImage(w, h, QImage.Format.Format_BGR888)
        self._view = self._pixels()
        self._view[...] = frame
        self.p = QPainter(self.image)
        self.p.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )

    def _pixels(self) -> NDArray[np.uint8]:
        """A NumPy view on the QImage memory, shape (H, W, 3) (rows may be padded by Qt)."""
        h, w = self.image.height(), self.image.width()
        bpl = self.image.bytesPerLine()
        ptr = self.image.bits()
        ptr.setsize(h * bpl)
        rows = np.frombuffer(ptr, dtype=np.uint8).reshape(h, bpl)
        return rows[:, : w * 3].reshape(h, w, 3)

    def end(self) -> None:
        self.p.end()
        self._frame[...] = self._view

    # ------------------------------------------------------------- shapes
    def shadow(self, r: QRectF, radius: float, strength: float = 0.16, spread: int = 6) -> None:
        """A soft drop shadow: a few translucent rounded rectangles, bigger and fainter."""
        self.p.setPen(Qt.PenStyle.NoPen)
        for k in range(spread, 0, -1):
            grow = k * 1.2
            self.p.setBrush(qcolor((120, 80, 40), strength / spread * 1.3))
            self.p.drawRoundedRect(
                r.adjusted(-grow, -grow + 3, grow, grow + 3), radius + grow, radius + grow
            )

    def rrect(
        self,
        r: QRectF,
        radius: float,
        top: tuple[int, int, int],
        bottom: tuple[int, int, int] | None = None,
        outline: tuple[int, int, int] | None = None,
        width: float = 1.5,
        alpha: float = 1.0,
    ) -> None:
        grad = QLinearGradient(r.topLeft(), r.bottomLeft())
        grad.setColorAt(0.0, qcolor(top, alpha))
        grad.setColorAt(1.0, qcolor(bottom or top, alpha))
        self.p.setBrush(grad)
        if outline is None:
            self.p.setPen(Qt.PenStyle.NoPen)
        else:
            self.p.setPen(QPen(qcolor(outline), width))
        self.p.drawRoundedRect(r, radius, radius)

    def text(
        self,
        s: str,
        x: float,
        y: float,
        px: float,
        color: tuple[int, int, int],
        align: str = "left",
        bold: bool = True,
    ) -> float:
        """Draw ``s`` with its top-left (or top-center) at (x, y); returns its width."""
        font = make_font(px, bold)
        self.p.setFont(font)
        self.p.setPen(qcolor(color))
        fm = QFontMetricsF(font)
        w = fm.horizontalAdvance(s)
        left = x - w / 2 if align == "center" else x
        self.p.drawText(QPointF(left, y + fm.ascent()), s)
        return w

    def text_in(
        self,
        r: QRectF,
        s: str,
        px: float,
        color: tuple[int, int, int],
        bold: bool = True,
    ) -> None:
        """Text centered in a rectangle (both ways), shrunk if it would not fit."""
        font = make_font(px, bold)
        fm = QFontMetricsF(font)
        while fm.horizontalAdvance(s) > r.width() - 8 and px > 8:
            px -= 1
            font = make_font(px, bold)
            fm = QFontMetricsF(font)
        self.p.setFont(font)
        self.p.setPen(qcolor(color))
        self.p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), s)

    def text_elided(
        self, s: str, x: float, y: float, px: float, color: tuple[int, int, int], max_w: float, bold: bool = True
    ) -> None:
        """Left-aligned text (top at y), cut with an ellipsis if it is wider than ``max_w``."""
        font = make_font(px, bold)
        fm = QFontMetricsF(font)
        self.p.setFont(font)
        self.p.setPen(qcolor(color))
        shown = fm.elidedText(s, Qt.TextElideMode.ElideRight, max_w)
        self.p.drawText(QPointF(x, y + fm.ascent()), shown)

    def triangle(self, cx: float, cy: float, size: float, direction: str, color) -> None:
        d = size if direction == "right" else -size
        poly = QPolygonF(
            [QPointF(cx + d, cy), QPointF(cx - d / 2, cy - size), QPointF(cx - d / 2, cy + size)]
        )
        self.p.setPen(Qt.PenStyle.NoPen)
        self.p.setBrush(qcolor(color))
        self.p.drawPolygon(poly)


def _qrect(r: Rect) -> QRectF:
    return QRectF(r.x, r.y, r.w, r.h)


# ----------------------------------------------------------------------------- icons
def _tool_icon(c: Canvas, name: str, cx: float, cy: float, s: float, color) -> None:
    """The icon of a drawing tool: what it draws (a pencil, a rectangle, an ellipse...), in a 26 px box."""
    p = c.p
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(qcolor(color), max(2.0, 2.6 * s), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    h = 13 * s
    if name == "rect":
        p.drawRect(QRectF(cx - h, cy - 0.75 * h, 2 * h, 1.5 * h))
    elif name == "ellipse":
        p.drawEllipse(QPointF(cx, cy), h, 0.8 * h)
    elif name == "triangle":
        p.drawPolygon(QPolygonF([QPointF(cx, cy - h), QPointF(cx + h, cy + 0.85 * h), QPointF(cx - h, cy + 0.85 * h)]))
    elif name == "line":
        p.drawLine(QPointF(cx - h, cy + 0.8 * h), QPointF(cx + h, cy - 0.8 * h))
    elif name == "arrow":
        tip, tail = QPointF(cx + h, cy - 0.8 * h), QPointF(cx - h, cy + 0.8 * h)
        p.drawLine(tail, tip)
        p.drawLine(tip, QPointF(tip.x() - 0.9 * h, tip.y() + 0.1 * h))
        p.drawLine(tip, QPointF(tip.x() - 0.1 * h, tip.y() + 0.9 * h))
    elif name == "text":
        p.drawLine(QPointF(cx - 0.8 * h, cy - 0.8 * h), QPointF(cx + 0.8 * h, cy - 0.8 * h))
        p.drawLine(QPointF(cx, cy - 0.8 * h), QPointF(cx, cy + 0.9 * h))
    else:  # "pen": a freehand stroke with a wavy line
        path = QPainterPath(QPointF(cx - h, cy + 0.4 * h))
        path.cubicTo(QPointF(cx - 0.5 * h, cy - 1.2 * h), QPointF(cx + 0.1 * h, cy + 1.3 * h), QPointF(cx + h, cy - 0.5 * h))
        p.drawPath(path)


def draw_icon_qt(c: Canvas, name: str, cx: float, cy: float, s: float) -> None:
    """Vector icons, in design units (1.0 = 1280 x 720 board), centered on (cx, cy)."""
    p = c.p
    p.save()
    p.translate(cx, cy)
    p.scale(s, s)
    p.setPen(Qt.PenStyle.NoPen)

    def grad(top, bottom, y0=-40, y1=40) -> QLinearGradient:
        g = QLinearGradient(0, y0, 0, y1)
        g.setColorAt(0, qcolor(top))
        g.setColorAt(1, qcolor(bottom))
        return g

    if name == "draw":  # painter's palette
        path = QPainterPath()
        path.addEllipse(QRectF(-44, -34, 88, 70))
        p.setBrush(grad((250, 240, 230), (225, 205, 185)))
        p.setPen(QPen(qcolor((190, 160, 130)), 2))
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        for dx, dy, col in (
            (-20, -9, (70, 70, 235)),
            (0, -20, (60, 200, 240)),
            (20, -9, (90, 190, 90)),
            (-15, 13, (235, 150, 60)),
        ):
            p.setBrush(qcolor(col))
            p.drawEllipse(QPointF(dx, dy), 8.5, 8.5)
        p.setBrush(qcolor((250, 244, 238)))  # thumb hole
        p.setPen(QPen(qcolor((190, 160, 130)), 2))
        p.drawEllipse(QPointF(23, 15), 9, 9)
    elif name == "images":  # photo
        p.setBrush(qcolor((255, 255, 255)))
        p.setPen(QPen(qcolor((200, 170, 140)), 2))
        p.drawRoundedRect(QRectF(-44, -34, 88, 68), 7, 7)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad((250, 200, 140), (225, 160, 90), -28, 28))
        p.drawRoundedRect(QRectF(-38, -28, 76, 56), 4, 4)
        p.setBrush(qcolor((90, 160, 90)))
        p.drawPolygon(
            QPolygonF(
                [QPointF(-38, 28), QPointF(-12, -6), QPointF(8, 16), QPointF(20, 2), QPointF(38, 28)]
            )
        )
        p.setBrush(qcolor((60, 210, 245)))
        p.drawEllipse(QPointF(22, -14), 7, 7)
    elif name == "lesson":  # open book
        p.setPen(QPen(qcolor((200, 160, 120)), 2))
        p.setBrush(qcolor((255, 252, 248)))
        p.drawPolygon(QPolygonF([QPointF(-46, -26), QPointF(0, -18), QPointF(0, 36), QPointF(-46, 28)]))
        p.setBrush(qcolor((248, 240, 232)))
        p.drawPolygon(QPolygonF([QPointF(46, -26), QPointF(0, -18), QPointF(0, 36), QPointF(46, 28)]))
        p.setPen(QPen(qcolor((210, 140, 70)), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for k in range(3):
            p.drawLine(QPointF(-37, -11 + k * 12), QPointF(-9, -7 + k * 12))
            p.drawLine(QPointF(9, -7 + k * 12), QPointF(37, -11 + k * 12))
    elif name == "settings":  # gear
        p.setBrush(grad((225, 215, 205), (190, 175, 160)))
        for k in range(8):
            p.save()
            p.rotate(k * 45)
            p.drawRoundedRect(QRectF(-7, -44, 14, 22), 3, 3)
            p.restore()
        p.drawEllipse(QPointF(0, 0), 31, 31)
        p.setBrush(qcolor((250, 244, 238)))
        p.drawEllipse(QPointF(0, 0), 13, 13)
    elif name == "documents":  # folder
        p.setBrush(qcolor((60, 170, 240)))
        path = QPainterPath()
        path.moveTo(-44, -26)
        path.lineTo(-12, -26)
        path.lineTo(-4, -16)
        path.lineTo(44, -16)
        path.lineTo(44, 32)
        path.lineTo(-44, 32)
        path.closeSubpath()
        p.drawPath(path)
        p.setBrush(grad((130, 225, 255), (80, 195, 250), -10, 32))
        p.drawRoundedRect(QRectF(-44, -8, 88, 40), 6, 6)
    elif name == "trash":  # bin
        p.setBrush(grad((225, 215, 205), (190, 178, 165)))
        p.drawPolygon(QPolygonF([QPointF(-30, -14), QPointF(30, -14), QPointF(24, 40), QPointF(-24, 40)]))
        p.setBrush(qcolor((215, 205, 195)))
        p.drawRoundedRect(QRectF(-38, -26, 76, 12, ), 4, 4)
        p.drawRoundedRect(QRectF(-10, -36, 20, 10), 3, 3)
        p.setPen(QPen(qcolor((165, 150, 135)), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for dx in (-12, 0, 12):
            p.drawLine(QPointF(dx, -4), QPointF(dx, 30))
    p.restore()


# ----------------------------------------------------------------------------- renderer
class QtUIRenderer:
    """Draws every screen of the interface with Qt."""

    PORTED = ("desktop", "draw", "images", "lesson", "documents", "settings")
    STATIC_BACKDROP = ("draw", "settings", "documents")  # screens whose background never changes: drawn once

    def __init__(self) -> None:
        self._backdrops: dict[tuple, NDArray[np.uint8]] = {}

    def _backdrop(self, ui: UIManager, frame: NDArray[np.uint8]) -> None:
        """Put the background of a static window (backdrop, title bar, panels, canvas) on ``frame``.

        Its shadows and grid are the most expensive part of a frame and never change, so they are drawn
        once (per screen, board size and title) and copied afterwards: the pointer does not lag behind.
        """
        title = ui._titles.get(ui.screen) or DEFAULT_TITLES.get(ui.screen, "")
        key = (ui.screen, frame.shape, title)
        cached = self._backdrops.get(key)
        if cached is not None:
            frame[...] = cached
            return
        c = Canvas(frame)
        try:
            self._window(ui, c)
        finally:
            c.end()
        if len(self._backdrops) >= 12:  # titles of lessons can be many: keep the memory bounded
            self._backdrops.clear()
        self._backdrops[key] = frame.copy()

    def draw(
        self, ui: UIManager, frame: NDArray[np.uint8], pointer: PointerSample | None
    ) -> None:
        if ui.screen not in self.PORTED:
            ui._draw_opencv(frame, pointer)
            return
        ui.hover(pointer)
        static = ui.screen in self.STATIC_BACKDROP
        if static:
            self._backdrop(ui, frame)
        c = Canvas(frame)
        try:
            if ui.screen == "desktop":
                self._desktop(ui, c)
            elif not static:
                self._window(ui, c)
            for control in ui.controls_for(ui.screen):
                if control.kind != "icon":
                    self._control(ui, c, control)
            if ui.screen == "settings":
                ui.menu.hover(pointer)
                self._menu(ui, c)
            elif ui.screen == "documents":
                self._documents_extras(ui, c)
        finally:
            c.end()

    # ---------------------------------------------------------------- common pieces
    def _bar(self, ui: UIManager, c: Canvas, r: Rect) -> None:
        t = ui.theme
        rect = _qrect(r)
        c.p.setPen(Qt.PenStyle.NoPen)
        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        grad.setColorAt(0, qcolor((255, 255, 255), 0.97))
        grad.setColorAt(1, qcolor(t.bar, 0.97))
        c.p.setBrush(grad)
        c.p.drawRect(rect)

    def _readout(self, c: Canvas, cx: float, cy: float, s: str, px: float, color) -> None:
        c.text_in(QRectF(cx - 120, cy - 22, 240, 44), s, px, color)

    # ---------------------------------------------------------------- screens
    def _desktop(self, ui: UIManager, c: Canvas) -> None:
        ctx, t = ui.ctx, ui.theme
        if ui._wallpaper is None:
            ui._wallpaper = make_wallpaper(ui.board, t)
        wall = ui._wallpaper
        c.p.drawImage(0, 0, QImage(wall.data, ctx.w, ctx.h, wall.strides[0], QImage.Format.Format_BGR888))
        top = ctx.by(662)
        self._bar(ui, c, Rect(0, top, ctx.w, ctx.h - top))
        c.p.fillRect(QRectF(0, top - 2, ctx.w, 2), qcolor(t.accent, 0.35))
        pressed = ui._pressed_id if ui._pressed_active() else None
        for i, icon in enumerate(ui.icons):
            area = _qrect(icon_rect(ctx, i))
            active = icon.id in (ui._hover_id, pressed)
            radius = 14 * ctx.s
            c.shadow(area, radius, 0.22 if active else 0.12, 5)
            if active:
                c.rrect(area, radius, (255, 245, 235), t.fill_hover, t.outline_hover, 2)
            else:
                c.rrect(area, radius, (255, 255, 255), t.fill_normal, t.outline_normal, 1.2)
            cx, cy = area.center().x(), area.top() + 54 * ctx.s
            draw_icon_qt(c, icon.id, cx, cy, ctx.s * 0.95)
            c.text_in(
                QRectF(area.left(), area.bottom() - 36 * ctx.s, area.width(), 30 * ctx.s),
                icon.label,
                19 * ctx.s,
                t.text,
            )

    def _window(self, ui: UIManager, c: Canvas) -> None:
        """Background (when nothing is behind), title bar, then what belongs to the screen."""
        ctx, t = ui.ctx, ui.theme
        screen = ui.screen
        if screen in ("draw", "settings", "documents"):  # no content layer behind: paint the backdrop
            bg = QLinearGradient(0, 0, 0, ctx.h)
            bg.setColorAt(0, qcolor(t.bg_top))
            bg.setColorAt(1, qcolor(t.bg_bottom))
            c.p.fillRect(QRectF(0, 0, ctx.w, ctx.h), bg)
        bar_h = ctx.ty(64)
        self._bar(ui, c, Rect(0, 0, ctx.w, bar_h))
        c.p.fillRect(QRectF(0, bar_h, ctx.w, 2), qcolor(t.accent, 0.45))
        title = ui._titles.get(screen) or DEFAULT_TITLES.get(screen, "")
        c.text(title, ctx.lx(26), ctx.ty(14), 34 * ctx.s, t.text)
        if screen == "draw":
            self._draw_panel(ui, c)
        elif screen in ("images", "lesson", "documents"):
            left = ctx.lx(196) if screen == "images" else 0
            bottom = ctx.by(634)
            self._bar(ui, c, Rect(left, bottom, ctx.w - left, ctx.h - bottom))
            c.p.fillRect(QRectF(left, bottom - 2, ctx.w - left, 2), qcolor(t.accent, 0.45))
            if screen == "images":
                self._bar(ui, c, Rect(0, bar_h + 2, left, bottom - bar_h - 2))
            cy = ctx.by(678)
            if screen == "lesson" and ui._lesson_page is not None:
                index, count = ui._lesson_page
                self._readout(c, ctx.lx(390), cy, f"{index + 1} / {count}", 26 * ctx.s, t.text)
            if screen == "images" and ui._zoom is not None:
                self._readout(c, ctx.lx(880), cy, f"{ui._zoom:.2f}x", 26 * ctx.s, t.text_dim)

    def _draw_panel(self, ui: UIManager, c: Canvas) -> None:
        ctx, t = ui.ctx, ui.theme
        radius = 18 * ctx.s
        panel = _qrect(ctx.rect_lt(16, 82, 168, 624))
        c.shadow(panel, radius, 0.10, 5)
        c.rrect(panel, radius, (255, 255, 255), t.panel, t.outline_normal, 1.5)
        c.text("Colors", ctx.lx(100), ctx.ty(98), 20 * ctx.s, t.text_dim, "center")
        c.text("Thickness", ctx.lx(100), ctx.ty(362), 20 * ctx.s, t.text_dim, "center")
        strip = _qrect(ctx.rect_lt(200, 82, 1064, TOOLBAR_HEIGHT))  # the tools: pen, shapes, text, fill, delete
        c.shadow(strip, radius, 0.10, 5)
        c.rrect(strip, radius, (255, 255, 255), t.panel, t.outline_normal, 1.5)
        area = _qrect(ui.content_area)
        c.shadow(area, radius, 0.12, 6)
        c.rrect(area, radius, t.canvas, t.canvas, t.outline_normal, 1.5)
        step = ctx.px(40)
        c.p.setPen(QPen(qcolor(t.grid), 1))
        x = area.left() + step
        while x < area.right() - 6:
            c.p.drawLine(QPointF(x, area.top() + 8), QPointF(x, area.bottom() - 8))
            x += step
        y = area.top() + step
        while y < area.bottom() - 6:
            c.p.drawLine(QPointF(area.left() + 8, y), QPointF(area.right() - 8, y))
            y += step

    def _menu(self, ui: UIManager, c: Canvas) -> None:
        """The settings menu: title with an accent underline, then one button per item."""
        menu, st, s = ui.menu, ui.menu.style, ui.ctx.s
        layout = menu.layout()
        if not layout:
            return
        cx = menu.area.x + menu.area.w / 2
        top = next(iter(layout.values())).y
        c.text_in(QRectF(cx - 300, top - 78, 600, 56), menu.title(), 46, st.color_text)
        c.p.setPen(Qt.PenStyle.NoPen)
        c.p.setBrush(qcolor(st.color_accent))
        c.p.drawRoundedRect(QRectF(cx - 45, top - 16, 90, 4), 2, 2)
        pressed_now = menu._pressed is not None and menu._clock() < menu._pressed_until
        labels = {item.id: item.label for item in menu._items()}
        for item_id, rect in layout.items():
            r = _qrect(rect)
            if pressed_now and item_id == menu._pressed:
                top_c, bot_c, outline = st.color_pressed, st.color_pressed, st.color_outline_pressed
            elif item_id == menu._hover:
                top_c, bot_c, outline = (255, 255, 255), st.color_hover, st.color_outline_hover
            else:
                top_c, bot_c, outline = (255, 255, 255), st.color_normal, st.color_outline
            radius = min(r.height() / 2, st.radius)
            c.shadow(r, radius, 0.14, 4)
            c.rrect(r, radius, top_c, bot_c, outline, 2)
            c.text_in(r, labels[item_id], r.height() * 0.42, st.color_text)

    def _documents_extras(self, ui: UIManager, c: Canvas) -> None:
        ctx, t = ui.ctx, ui.theme
        if not ui._documents:
            area = ui.content_area
            self._readout(c, area.x + area.w / 2, area.y + area.h / 2, "No lessons yet", 34 * ctx.s, t.text_dim)
        elif len(ui._documents) > CARDS_PER_PAGE:
            pages = (len(ui._documents) - 1) // CARDS_PER_PAGE + 1
            self._readout(c, ctx.lx(640), ctx.by(678), f"{ui._docs_page + 1} / {pages}", 26 * ctx.s, t.text)

    # ---------------------------------------------------------------- controls
    def _control(self, ui: UIManager, c: Canvas, ctl: Control) -> None:
        t, s = ui.theme, ui.ctx.s
        hover = ctl.id == ui._hover_id
        pressed = ctl.id == ui._pressed_id and ui._pressed_active()
        selected = ui._is_selected(ctl)
        r = _qrect(ctl.rect)
        if ctl.kind == "swatch":
            assert ctl.color is not None
            cx, cy, rad = r.center().x(), r.center().y(), r.width() / 2
            c.p.setPen(Qt.PenStyle.NoPen)
            c.p.setBrush(qcolor((120, 80, 40), 0.18))
            c.p.drawEllipse(QPointF(cx + 1, cy + 3), rad + 1, rad + 1)
            c.p.setBrush(qcolor((255, 255, 255)))
            c.p.setPen(QPen(qcolor((190, 165, 140)), 1.5))
            c.p.drawEllipse(QPointF(cx, cy), rad, rad)
            c.p.setPen(Qt.PenStyle.NoPen)
            c.p.setBrush(qcolor(ctl.color))
            c.p.drawEllipse(QPointF(cx, cy), rad - 3, rad - 3)
            if selected or hover:
                c.p.setBrush(Qt.BrushStyle.NoBrush)
                c.p.setPen(QPen(qcolor(t.accent if selected else t.outline_hover), max(3, 4 * s)))
                c.p.drawEllipse(QPointF(cx, cy), rad + 6 * s, rad + 6 * s)
            return
        if ctl.kind == "tool":  # a tool of the strip above the canvas, drawn as a small icon
            fill_top, fill_bot, outline = (255, 255, 255), t.fill_normal, t.outline_normal
            if pressed:
                fill_top = fill_bot = t.fill_pressed
            elif selected:
                fill_top = fill_bot = t.fill_hover
                outline = t.accent
            elif hover:
                fill_bot, outline = t.fill_hover, t.outline_hover
            c.shadow(r, 10 * s, 0.12, 3)
            c.rrect(r, 10 * s, fill_top, fill_bot, outline, 2.4 if selected else 1.3)
            _tool_icon(c, ctl.value or "", r.center().x(), r.center().y(), s, t.accent if selected else t.text)
            return
        if ctl.kind == "thumb":  # a thumbnail of the image strip (a NumPy picture) with a ring
            thumb = np.ascontiguousarray(ui._thumbnails[int(ctl.value or 0)])
            th, tw = thumb.shape[:2]
            img = QImage(thumb.data, tw, th, thumb.strides[0], QImage.Format.Format_BGR888).copy()
            c.shadow(r, 6 * s, 0.10, 3)
            c.p.drawImage(QPointF(r.x(), r.y()), img)
            c.p.setBrush(Qt.BrushStyle.NoBrush)
            c.p.setPen(QPen(qcolor(t.accent if selected else (200, 180, 160)), 3 * s if selected else 1.2))
            c.p.drawRoundedRect(r, 4, 4)
            return
        fill_top, fill_bot, outline = (255, 255, 255), t.fill_normal, t.outline_normal
        if pressed:
            fill_top, fill_bot, outline = t.fill_pressed, t.fill_pressed, t.outline_pressed
        elif selected:
            fill_top, fill_bot, outline = t.fill_hover, t.fill_hover, t.accent
        elif hover:
            fill_top, fill_bot, outline = (255, 255, 255), t.fill_hover, t.outline_hover
        if ctl.kind == "card":  # a lesson card: book icon, title, second line
            radius = 16 * s
            c.shadow(r, radius, 0.14, 4)
            c.rrect(r, radius, fill_top, fill_bot, outline, 2 if selected else 1.4)
            cy = r.center().y()
            draw_icon_qt(c, "lesson", r.left() + 62 * s, cy, 0.8 * s)
            tx, tw = r.left() + 126 * s, r.width() - 142 * s
            c.text_elided(ctl.label, tx, cy - 36 * s, 26 * s, t.text, tw)
            if ctl.subtitle:
                c.text_elided(ctl.subtitle, tx, cy + 8 * s, 20 * s, t.text_dim, tw, bold=False)
            return
        radius = min(r.height() / 2, 16 * s)
        if ctl.kind == "stroke":
            c.shadow(r, radius, 0.12, 4)
            c.rrect(r, radius, fill_top, fill_bot, outline, 2 if selected else 1.3)
            c.p.setPen(
                QPen(qcolor(t.text), max(2, ctl.thickness * s), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            )
            c.p.drawLine(QPointF(r.left() + 26 * s, r.center().y()), QPointF(r.right() - 26 * s, r.center().y()))
            return
        # "pill": a text button (Home, Reset, Undo, Clear, Previous, Next, Zoom...)
        disabled = ui._is_disabled(ctl)
        if disabled:
            fill_top = fill_bot = t.fill_disabled
            outline = t.outline_normal
        else:
            c.shadow(r, radius, 0.14, 4)
        c.rrect(r, radius, fill_top, fill_bot, outline, 2 if selected else 1.3)
        color = t.text_disabled if disabled else t.text
        px = r.height() * (0.46 if r.height() < ui.ctx.px(44) else 0.44)
        label_rect = r
        if ctl.arrow:
            label_rect = r.adjusted(18 * s, 0, 0, 0) if ctl.arrow == "left" else r.adjusted(0, 0, -18 * s, 0)
            ax = r.left() + 20 * s if ctl.arrow == "left" else r.right() - 20 * s
            c.triangle(ax, r.center().y(), 8 * s, ctl.arrow, color)
        c.text_in(label_rect, ctl.label, px, color)
