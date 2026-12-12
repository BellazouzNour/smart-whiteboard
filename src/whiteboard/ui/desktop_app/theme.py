"""SmartBoard look: two light themes, the stylesheet and the vector icons.

Edit this file to change colours, fonts, sizes or icons. It knows nothing about the
application logic (main_window.py imports it, never the other way round).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str  # page background
    bar: str  # top bar
    card: str  # buttons and inputs
    tile: str  # big cards (home, course library)
    panel: str  # side panels
    border: str
    text: str
    muted: str
    accent: str
    accent_dark: str
    accent_text: str  # text on top of the accent colour
    hover: str
    soft: str  # light tint of the accent (icon discs, pressed buttons)
    surround: str  # area around a page in the viewers


WHITE = Theme(
    "White", bg="#FFFFFF", bar="#FFFFFF", card="#FFFFFF", tile="#F6F8FC", panel="#F6F8FC",
    border="#DCE4F0", text="#1B2B44", muted="#66768D", accent="#2F6BED", accent_dark="#2457C9",
    accent_text="#FFFFFF", hover="#EAF1FE", soft="#DCE8FF", surround="#EEF2F8",
)
BLUE = Theme(
    "Blue", bg="#E5EFFD", bar="#F3F8FF", card="#FFFFFF", tile="#FFFFFF", panel="#F3F8FF",
    border="#BCD1EF", text="#15305A", muted="#58709A", accent="#3A82F7", accent_dark="#2B6AD6",
    accent_text="#FFFFFF", hover="#DAE9FE", soft="#C9DFFF", surround="#D3E3FA",
)
THEMES = {"White": WHITE, "Blue": BLUE}

_current = [WHITE]


def cur() -> Theme:
    """The theme in use (custom-painted widgets read their colours here)."""
    return _current[0]


def set_current(t: Theme) -> None:
    _current[0] = t


FONT_FAMILY = '"Segoe UI", "Inter", "Roboto", "Helvetica Neue", Arial, sans-serif'


def stylesheet(t: Theme) -> str:
    return f"""
* {{ font-family: {FONT_FAMILY}; }}
QMainWindow, QWidget#root {{ background: {t.bg}; }}
QWidget {{ color: {t.text}; font-size: 15px; }}
QLabel {{ background: transparent; }}
QLabel[role="h1"] {{ font-size: 36px; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: 22px; font-weight: 700; }}
QLabel[role="muted"] {{ color: {t.muted}; }}
QLabel[role="section"] {{ color: {t.muted}; font-size: 13px; font-weight: 600; }}
QFrame#topbar {{ background: {t.bar}; border-bottom: 1px solid {t.border}; }}
QFrame#panel {{ background: {t.panel}; border: 1px solid {t.border}; border-radius: 16px; }}
QFrame#sheet {{ background: {t.card}; border: 1px solid {t.border}; border-radius: 18px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QPushButton {{ background: {t.card}; border: 1px solid {t.border}; border-radius: 14px;
    padding: 6px 14px; font-weight: 600; min-height: 28px; }}
QPushButton:hover {{ background: {t.hover}; border-color: {t.accent}; }}
QPushButton:pressed {{ background: {t.soft}; }}
QPushButton:checked {{ background: {t.accent}; color: {t.accent_text}; border-color: {t.accent}; }}
QPushButton:checked:hover {{ background: {t.accent_dark}; }}
QPushButton:disabled {{ color: {t.muted}; background: {t.panel}; border-color: {t.border}; }}
QPushButton[role="nav"] {{ padding: 8px 18px; font-size: 16px; min-height: 30px; }}
QPushButton[role="primary"] {{ background: {t.accent}; color: {t.accent_text}; border-color: {t.accent}; }}
QPushButton[role="primary"]:hover {{ background: {t.accent_dark}; border-color: {t.accent_dark}; }}
QPushButton[role="tool"] {{ min-height: 32px; padding: 6px 8px; }}
QPushButton[role="icon"] {{ padding: 6px; min-width: 32px; }}
QLineEdit, QSpinBox {{ background: {t.card}; border: 1px solid {t.border}; border-radius: 12px;
    padding: 6px 12px; min-height: 30px; selection-background-color: {t.accent}; }}
QLineEdit:focus, QSpinBox:focus {{ border-color: {t.accent}; }}
QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ border: 2px solid transparent; border-radius: 12px; padding: 4px; }}
QListWidget::item:hover {{ background: {t.hover}; }}
QListWidget::item:selected {{ border-color: {t.accent}; background: {t.soft}; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t.border}; border-radius: 4px; min-height: 36px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t.border}; border-radius: 4px; min-width: 36px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QDialog, QMessageBox {{ background: {t.bg}; }}
QMenu {{ background: {t.card}; color: {t.text}; border: 1px solid {t.border}; padding: 6px; }}
QMenu::item {{ background: transparent; color: {t.text}; padding: 8px 28px; }}
QMenu::item:selected {{ background: {t.accent}; color: {t.accent_text}; }}
QMenu::item:disabled {{ color: {t.muted}; }}
QFileDialog QListView, QFileDialog QTreeView, QComboBox QAbstractItemView {{ background: {t.card};
    color: {t.text}; alternate-background-color: {t.panel}; border: 1px solid {t.border};
    selection-background-color: {t.accent}; selection-color: {t.accent_text}; }}
QFileDialog QListView::item:selected, QFileDialog QTreeView::item:selected {{ background: {t.accent};
    color: {t.accent_text}; }}
QHeaderView {{ background: {t.panel}; }}
QHeaderView::section {{ background: {t.panel}; color: {t.text}; border: 1px solid {t.border}; padding: 4px 8px; }}
QComboBox {{ background: {t.card}; color: {t.text}; border: 1px solid {t.border}; border-radius: 8px; padding: 4px 8px; }}
QToolButton {{ background: {t.card}; border: 1px solid {t.border}; border-radius: 8px; padding: 4px; }}
QToolButton:hover {{ background: {t.hover}; border-color: {t.accent}; }}
QToolTip {{ background: {t.text}; color: {t.bg}; border: none; padding: 6px 8px; }}
"""


# ----------------------------------------------------------------------------- icons
def _draw(name: str, p: QPainter, color: QColor) -> None:
    """Draw the icon ``name`` on a 24 x 24 grid: line art, 2 px round strokes."""
    pen = QPen(color, 2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    def poly(*pts: tuple[float, float], close: bool = True) -> None:
        q = QPolygonF([QPointF(x, y) for x, y in pts])
        p.drawPolygon(q) if close else p.drawPolyline(q)

    def line(x1: float, y1: float, x2: float, y2: float) -> None:
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    if name == "home":
        poly((3, 11), (12, 3), (21, 11), close=False)
        poly((5, 10), (5, 21), (19, 21), (19, 10), close=False)
        poly((10, 21), (10, 14), (14, 14), (14, 21), close=False)
    elif name == "hand":
        for x, y in ((8, 6), (11, 4), (14, 5), (17, 7)):
            line(x, y, x, 12)
        poly((17, 11), (17, 17), (14, 21), (10, 21), (5, 14), (6, 12.5), (8, 14), (8, 11), close=False)
    elif name == "pen":
        poly((4, 20), (5.5, 14.5), (16, 4), (20, 8), (9.5, 18.5))
        line(13.5, 6.5, 17.5, 10.5)
    elif name == "marker":
        p.save()
        p.translate(13, 10)
        p.rotate(40)
        p.drawRoundedRect(QRectF(-3.5, -9, 7, 12), 1.5, 1.5)
        poly((-3.5, 3), (3.5, 3), (1.5, 8), (-1.5, 8))
        p.restore()
        line(4, 21, 12, 21)
    elif name == "eraser":
        p.save()
        p.translate(12, 11)
        p.rotate(-40)
        p.drawRoundedRect(QRectF(-4.5, -8, 9, 16), 2, 2)
        line(-4.5, 1, 4.5, 1)
        p.restore()
        line(13, 21, 21, 21)
    elif name == "line":
        line(4, 20, 20, 4)
    elif name == "rect":
        p.drawRoundedRect(QRectF(4, 6, 16, 12), 2, 2)
    elif name == "triangle":
        poly((12, 4), (21, 19), (3, 19))
    elif name == "ellipse":
        p.drawEllipse(QRectF(3, 6, 18, 12))
    elif name == "book":
        p.drawRoundedRect(QRectF(5, 3, 14, 18), 2, 2)
        line(9, 8, 15, 8)
        line(9, 12, 15, 12)
        line(9, 16, 13, 16)
    elif name == "image":
        p.drawRoundedRect(QRectF(3, 4, 18, 16), 2.5, 2.5)
        p.drawEllipse(QPointF(8.5, 9.5), 1.6, 1.6)
        poly((4, 18), (10, 12.5), (14, 16), (17, 13), (20.5, 17), close=False)
    elif name == "gear":
        p.drawEllipse(QPointF(12, 12), 3, 3)
        p.drawEllipse(QPointF(12, 12), 6.8, 6.8)
        for k in range(8):
            a = k * math.pi / 4
            line(12 + 6.8 * math.cos(a), 12 + 6.8 * math.sin(a), 12 + 10 * math.cos(a), 12 + 10 * math.sin(a))
    elif name == "theme":
        p.drawEllipse(QPointF(12, 12), 8, 8)
        p.setBrush(color)
        p.drawChord(QRectF(4, 4, 16, 16), 90 * 16, 180 * 16)
    elif name in ("undo", "redo"):
        if name == "redo":
            p.translate(24, 0)
            p.scale(-1, 1)
        path = QPainterPath(QPointF(5, 11))
        path.cubicTo(QPointF(10, 5), QPointF(20, 8), QPointF(20, 17))
        p.drawPath(path)
        poly((9.5, 6.5), (5, 11), (10, 15), close=False)
    elif name == "trash":
        line(4, 6, 20, 6)
        poly((6, 6), (7, 21), (17, 21), (18, 6), close=False)
        poly((9, 6), (9, 3), (15, 3), (15, 6), close=False)
        line(10, 10, 10, 17)
        line(14, 10, 14, 17)
    elif name == "rotate":
        p.drawArc(QRectF(4, 5, 15, 15), 40 * 16, 270 * 16)
        poly((19.5, 3), (19.5, 9), (13.5, 9), close=False)
    elif name in ("search", "zoom_in", "zoom_out"):
        p.drawEllipse(QPointF(10, 10), 6, 6)
        line(14.5, 14.5, 20, 20)
        if name != "search":
            line(7, 10, 13, 10)
        if name == "zoom_in":
            line(10, 7, 10, 13)
    elif name == "fit":
        poly((4, 9), (4, 4), (9, 4), close=False)
        poly((15, 4), (20, 4), (20, 9), close=False)
        poly((20, 15), (20, 20), (15, 20), close=False)
        poly((9, 20), (4, 20), (4, 15), close=False)
    elif name == "import":
        line(12, 3, 12, 15)
        poly((7, 10), (12, 15), (17, 10), close=False)
        poly((4, 15), (4, 20), (20, 20), (20, 15), close=False)
    elif name == "folder":
        poly((3, 6), (9, 6), (11, 9), (21, 9), (21, 19), (3, 19))
    elif name == "play":
        p.setBrush(color)
        poly((8, 5), (19, 12), (8, 19))
    elif name == "back":
        poly((15, 5), (8, 12), (15, 19), close=False)
    elif name == "next":
        poly((9, 5), (16, 12), (9, 19), close=False)
    elif name == "grid":
        for x, y in ((4, 4), (13, 4), (4, 13), (13, 13)):
            p.drawRoundedRect(QRectF(x, y, 7, 7), 1.5, 1.5)
    elif name == "close":
        line(6, 6, 18, 18)
        line(18, 6, 6, 18)
    else:
        p.drawRect(QRectF(5, 5, 14, 14))


@lru_cache(maxsize=None)
def pixmap(name: str, color: str, size: int) -> QPixmap:
    """The icon as a sharp (2x) pixmap of ``size`` logical pixels."""
    dpr = 2.0
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 24, size / 24)
    _draw(name, p, QColor(color))
    p.end()
    return pm


def make_icon(name: str, color: str, color_on: str | None = None, size: int = 22) -> QIcon:
    """An icon for a button; ``color_on`` is used when a checkable button is checked."""
    icon = QIcon()
    icon.addPixmap(pixmap(name, color, size), QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(pixmap(name, color_on or color, size), QIcon.Mode.Normal, QIcon.State.On)
    return icon