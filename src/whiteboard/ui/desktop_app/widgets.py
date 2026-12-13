from __future__ import annotations

from .common import *
from .drawing import AnnotView
from .primitives import shrink
from .sources import ImageFileSource, list_images


# ============================================================================= 3. small widgets
def mk(text: str = "", icon: str | None = None, role: str = "action", checkable: bool = False, tip: str = "") -> QPushButton:
    """A themed button. ``role``: action | primary | tool | nav | icon (see theme.stylesheet)."""
    b = QPushButton(text)
    b.setProperty("role", role)
    b.setCheckable(checkable)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # keys always reach the window (arrows, Esc...)
    b.setIconSize(QSize(22, 22))
    if tip:
        b.setToolTip(tip)
    if icon:
        b._icon_name = icon
        _paint_icon(b)
    return b


def _paint_icon(b: QPushButton) -> None:
    t = theme.cur()
    normal = t.accent_text if b.property("role") == "primary" else t.text
    b.setIcon(make_icon(b._icon_name, normal, t.accent_text if b.isCheckable() else None))


def refresh_icons(root: QWidget) -> None:
    """Re-colour every icon after a theme change."""
    for b in root.findChildren(QPushButton):
        if getattr(b, "_icon_name", None):
            _paint_icon(b)


def label(text: str, role: str = "") -> QLabel:
    lab = QLabel(text)
    if role:
        lab.setProperty("role", role)
    return lab


def font(px: int, bold: bool = False) -> QFont:
    f = QFont()
    f.setPixelSize(px)
    f.setBold(bold)
    return f


def shadow(widget: QWidget) -> None:
    fx = QGraphicsDropShadowEffect(widget)
    fx.setBlurRadius(28)
    fx.setOffset(0, 6)
    fx.setColor(QColor(30, 60, 120, 45))
    widget.setGraphicsEffect(fx)


class Swatch(QPushButton):
    """A round colour sample."""

    def __init__(self, color: str) -> None:
        super().__init__()
        self.color = QColor(color)
        self.setCheckable(True)
        self.setFixedSize(46, 46)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip(color)

    def paintEvent(self, _e) -> None:
        t = theme.cur()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        full = QRectF(self.rect())
        if self.isChecked() or self.underMouse():
            p.setPen(QPen(QColor(t.accent), 3 if self.isChecked() else 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(full.adjusted(2, 2, -2, -2))
        p.setPen(QPen(QColor(t.border), 1))
        p.setBrush(self.color)
        p.drawEllipse(full.adjusted(8, 8, -8, -8))


class SizeButton(QPushButton):
    """A pen thickness: a button showing a dot of that size."""

    def __init__(self, size: int) -> None:
        super().__init__()
        self.pen_size = size
        self.setCheckable(True)
        self.setFixedSize(46, 46)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip(f"Thickness {size}")

    def paintEvent(self, _e) -> None:
        t = theme.cur()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        checked = self.isChecked()
        p.setPen(QPen(QColor(t.accent if (checked or self.underMouse()) else t.border), 1))
        p.setBrush(QColor(t.accent if checked else (t.hover if self.underMouse() else t.card)))
        p.drawRoundedRect(r, 14, 14)
        d = 4 + self.pen_size * 0.75
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t.accent_text if checked else t.text))
        p.drawEllipse(r.center(), d / 2, d / 2)


class ToolPanel(QScrollArea):
    """Left panel: tools, colours, thickness, undo / redo / clear. It drives one AnnotView."""

    def __init__(self, view: AnnotView, tools: list[tuple[str, str, str]], default_tool: str) -> None:
        super().__init__()
        self.view = view
        self._picker: QFrame | None = None  # list of images to insert
        self.setWidgetResizable(True)
        self.setFixedWidth(252)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        box = QFrame()
        box.setObjectName("panel")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(8)

        lay.addWidget(label("Tools", "section"))
        grid = QGridLayout()
        grid.setSpacing(8)
        group = QButtonGroup(self)
        for i, (tool, text, icon) in enumerate(tools):
            b = mk(text, icon, "tool", True)
            b.clicked.connect(partial(self._set_tool, tool))
            group.addButton(b)
            grid.addWidget(b, i // 2, i % 2)
            if tool == default_tool:
                b.setChecked(True)
        lay.addLayout(grid)
        self._set_tool(default_tool)
        self.image_btn = mk("Insert image", "image")
        self.image_btn.clicked.connect(self._insert_image)
        lay.addWidget(self.image_btn)

        lay.addSpacing(6)
        lay.addWidget(label("Colours", "section"))
        grid = QGridLayout()
        grid.setSpacing(2)
        group = QButtonGroup(self)
        for i, c in enumerate(PALETTE):
            s = Swatch(c)
            s.clicked.connect(partial(self._set_color, c))
            group.addButton(s)
            grid.addWidget(s, i // 4, i % 4)
            if i == 0:
                s.setChecked(True)
        lay.addLayout(grid)

        lay.addSpacing(6)
        lay.addWidget(label("Thickness", "section"))
        row = QHBoxLayout()
        row.setSpacing(2)
        group = QButtonGroup(self)
        for s in SIZES:
            b = SizeButton(s)
            b.clicked.connect(partial(self._set_size, s))
            group.addButton(b)
            row.addWidget(b)
            if s == view.pen_size:
                b.setChecked(True)
        lay.addLayout(row)

        lay.addSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(6)
        for tip, icon, fn in (("Undo (Ctrl+Z)", "undo", view.undo), ("Redo (Ctrl+Y)", "redo", view.redo),
                              ("Clear this page", "trash", view.clear_ink)):
            b = mk("", icon, "icon", tip=tip)
            b.setMinimumHeight(44)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)
        lay.addStretch(1)
        self.setWidget(box)

    def _insert_image(self) -> None:
        """Choose an imported image, in a panel inside the window so the pointer stays visible."""
        if self._picker is not None:
            self._close_picker()
            return
        paths = list_images(IMAGES_DIR) if IMAGES_DIR.exists() else []
        if not paths:
            self.view.toast("Import images first in the Images page")
            return
        win = self.window()
        box = self._picker = QFrame(win)
        box.setObjectName("sheet")
        grid = QGridLayout(box)
        for i, path in enumerate(paths[-20:]):
            thumb = shrink(ImageFileSource([path], "").surface(0).base, 120, 80)
            b = mk()
            b.setIcon(QIcon(QPixmap.fromImage(thumb)))
            b.setIconSize(QSize(120, 80))
            b.setFixedSize(140, 96)
            b.clicked.connect(partial(self._pick_image, path))
            grid.addWidget(b, i // 4, i % 4)
        close = mk("Close", "close")
        close.clicked.connect(self._close_picker)
        grid.addWidget(close, 5, 0, 1, 4)
        box.adjustSize()
        box.move((win.width() - box.width()) // 2, (win.height() - box.height()) // 2)
        box.show()
        box.raise_()

    def _pick_image(self, path: Path, _checked: bool = False) -> None:
        self._close_picker()
        self.view.insert_picture(ImageFileSource([path], "").surface(0).base)

    def _close_picker(self, _checked: bool = False) -> None:
        if self._picker is not None:
            self._picker.hide()
            self._picker.deleteLater()
            self._picker = None

    def hideEvent(self, e) -> None:  # page change
        self._close_picker()
        super().hideEvent(e)

    def _set_tool(self, tool: str) -> None:
        self.view.tool = tool
        self.view.update()

    def _set_color(self, color: str) -> None:
        self.view.color = QColor(color)

    def _set_size(self, size: int) -> None:
        self.view.pen_size = size
        self.view.update()


class InkButton(QPushButton):
    """A tool of the top bar. Like in Edge, a small chevron opens its colour / thickness."""

    chosen = pyqtSignal(bool)  # True = open the options

    def __init__(self, icon: str, tip: str, options: bool) -> None:
        super().__init__()
        self.options, self.color = options, None
        self.setProperty("role", "icon")
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip(tip)
        self.setIconSize(QSize(22, 22))
        self.setFixedSize(62 if options else 48, 44)
        if options:
            self.setStyleSheet("text-align: left; padding-left: 10px;")
        self._icon_name = icon
        _paint_icon(self)

    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton:
            return
        # chevron zone, or a second click on the tool already selected
        wanted = self.options and (self.isChecked() or e.position().x() > self.width() - 24)
        self.setChecked(True)
        self.chosen.emit(wanted)

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        if not self.options:
            return
        t = theme.cur()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(t.accent_text if self.isChecked() else t.muted), 2))
        x, y = self.width() - 13, self.height() / 2
        p.drawPolyline(QPolygonF([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)]))
        if self.color:
            p.setPen(QPen(QColor("white"), 1))
            p.setBrush(QColor(self.color))
            p.drawRoundedRect(QRectF(10, self.height() - 9, 22, 5), 2, 2)


class InkBar(QWidget):
    """Hand, pen, marker, eraser, undo, redo in one row. Each tool keeps its own settings."""

    TOOLS = (("view", "hand", "Move (left click: zoom in, right click: zoom out)"),
             ("pen", "pen", "Pen"), ("marker", "marker", "Marker"), ("eraser", "eraser", "Eraser"))

    def __init__(self, view: AnnotView) -> None:
        super().__init__()
        self.view = view
        self.prefs = {"pen": [PALETTE[0], SIZES[1]], "marker": [PALETTE[6], SIZES[1]],
                      "eraser": [None, SIZES[1]]}
        self.flyout: QFrame | None = None
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.buttons: dict[str, InkButton] = {}
        group = QButtonGroup(self)
        for tool, icon, tip in self.TOOLS:
            b = InkButton(icon, tip, tool != "view")
            b.color = self.prefs.get(tool, [None])[0]
            b.chosen.connect(partial(self._choose, tool))
            group.addButton(b)
            self.buttons[tool] = b
            row.addWidget(b)
        for tip, icon, fn in (("Undo", "undo", view.undo), ("Redo", "redo", view.redo)):
            b = mk("", icon, "icon", tip=tip)
            b.setMinimumSize(48, 44)
            b.clicked.connect(fn)
            row.addWidget(b)
        view.pressed.connect(self.close_flyout)
        view.tool = "view"
        self.buttons["view"].setChecked(True)

    def _choose(self, tool: str, options: bool) -> None:
        was_open = self.flyout is not None and self.view.tool == tool
        self.close_flyout()
        self.view.tool = tool
        if tool in self.prefs:
            color, self.view.pen_size = self.prefs[tool]
            if color:
                self.view.color = QColor(color)
        self.view.update()
        if options and not was_open:
            self._open(tool)

    def _open(self, tool: str) -> None:
        win = self.window()
        box = self.flyout = QFrame(win)
        box.setObjectName("sheet")
        lay = QVBoxLayout(box)
        color, size = self.prefs[tool]
        if color:
            lay.addWidget(label("Colour", "section"))
            grid = QGridLayout()
            group = QButtonGroup(box)
            for i, c in enumerate(PALETTE):
                sw = Swatch(c)
                sw.setChecked(c == color)
                sw.clicked.connect(partial(self._set, tool, 0, c))
                group.addButton(sw)
                grid.addWidget(sw, i // 4, i % 4)
            lay.addLayout(grid)
        lay.addWidget(label("Thickness", "section"))
        row = QHBoxLayout()
        group = QButtonGroup(box)
        for v in SIZES:
            b = SizeButton(v)
            b.setChecked(v == size)
            b.clicked.connect(partial(self._set, tool, 1, v))
            group.addButton(b)
            row.addWidget(b)
        lay.addLayout(row)
        box.adjustSize()
        anchor = self.buttons[tool]
        pos = anchor.mapTo(win, anchor.rect().bottomLeft())
        box.move(max(8, min(pos.x(), win.width() - box.width() - 8)), pos.y() + 8)
        box.show()
        box.raise_()

    def _set(self, tool: str, k: int, value, _checked: bool = False) -> None:
        self.prefs[tool][k] = value
        if k == 0:
            self.view.color = QColor(value)
            self.buttons[tool].color = value
            self.buttons[tool].update()
        else:
            self.view.pen_size = value

    def close_flyout(self) -> None:
        if self.flyout is not None:
            self.flyout.hide()
            self.flyout.deleteLater()
            self.flyout = None

    def hideEvent(self, e) -> None:  # page change, presentation
        self.close_flyout()
        super().hideEvent(e)


class PointerOverlay(QWidget):
    """The visible pointer: a ring that follows the pointer and flashes on each click.

    The window moves it (MainWindow._poll), so it works the same with the mouse and with
    a backend that moves the pointer.
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.radius = 16
        self.shape = "arrow"
        self.flash_kind = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._end_flash)
        self.set_radius(self.radius)

    def set_radius(self, r: int) -> None:
        self.radius = r
        side = 5 * r + 16
        self.setFixedSize(side, side)
        self.setVisible(r > 0)
        self.update()

    def set_shape(self, shape: str) -> None:
        if shape != self.shape:
            self.shape = shape
            self.update()

    def flash(self, kind: str) -> None:
        self.flash_kind = kind
        self.update()
        self._timer.start(220)

    def _end_flash(self) -> None:
        self.flash_kind = ""
        self.update()

    def paintEvent(self, _e) -> None:
        t = theme.cur()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        if self.flash_kind:  # left click = accent, right click = orange
            fill = QColor(t.accent) if self.flash_kind == "left" else QColor("#F59E0B")
            fill.setAlpha(120)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill)
            p.drawEllipse(c, self.radius, self.radius)
        if self.shape == "arrow":
            k = self.radius / 16
            tip = ((0, 0), (0, 34), (8, 27), (14, 39), (20, 36), (14, 25), (25, 24))
            p.setPen(QPen(QColor("white"), 2))
            p.setBrush(QColor("black"))
            p.drawPolygon(QPolygonF([c + QPointF(x * k, y * k) for x, y in tip]))
            return
        if self.shape == "zoom":
            r = self.radius * 0.8
            for colour, width in (("white", 7), ("black", 3)):
                p.setPen(QPen(QColor(colour), width))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(c, r, r)
                p.drawLine(c + QPointF(r * 0.72, r * 0.72), c + QPointF(r * 1.7, r * 1.7))
                p.drawLine(c - QPointF(r * 0.55, 0), c + QPointF(r * 0.55, 0))
                p.drawLine(c - QPointF(0, r * 0.55), c + QPointF(0, r * 0.55))
            return
        p.setPen(QPen(QColor("white"), 6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, self.radius * 0.85, self.radius * 0.85)
        p.setPen(QPen(QColor(t.accent), 3))
        p.drawEllipse(c, self.radius * 0.85, self.radius * 0.85)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t.accent))
        p.drawEllipse(c, 3, 3)


class PaintButton(QPushButton):
    """Base for the big custom-painted buttons (cards, rows)."""

    def __init__(self) -> None:
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def frame(self, p: QPainter, r: QRectF, radius: float, fill: str) -> None:
        t = theme.cur()
        hov = self.underMouse()
        p.setPen(QPen(QColor(t.accent if hov else t.border), 2 if hov else 1))
        p.setBrush(QColor(t.hover if (hov and fill == t.card) else fill))
        p.drawRoundedRect(r, radius, radius)


class HomeCard(PaintButton):
    """A big activity card of the home page."""

    def __init__(self, title: str, subtitle: str, tag: str, icon: str) -> None:
        super().__init__()
        self.title, self.subtitle, self.tag, self.icon_name = title, subtitle, tag, icon
        self.setMinimumSize(250, 300)
        self.setMaximumWidth(380)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        shadow(self)

    def paintEvent(self, _e) -> None:
        t = theme.cur()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        self.frame(p, r, 26, t.tile)
        p.setFont(font(13, True))
        tw = p.fontMetrics().horizontalAdvance(self.tag) + 26
        tag = QRectF(r.right() - tw - 16, r.top() + 16, tw, 28)
        p.setPen(QPen(QColor(t.accent), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(tag, 14, 14)
        p.setPen(QColor(t.accent))
        p.drawText(tag, Qt.AlignmentFlag.AlignCenter, self.tag)
        cx, cy, rad = r.center().x(), r.top() + r.height() * 0.36, 54
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t.soft))
        p.drawEllipse(QPointF(cx, cy), rad, rad)
        p.drawPixmap(QPointF(cx - 30, cy - 30), theme.pixmap(self.icon_name, t.accent, 60))
        p.setFont(font(27, True))
        p.setPen(QColor(t.text))
        p.drawText(QRectF(r.left(), cy + rad + 16, r.width(), 40), Qt.AlignmentFlag.AlignCenter, self.title)
        p.setFont(font(15))
        p.setPen(QColor(t.muted))
        p.drawText(QRectF(r.left() + 22, cy + rad + 62, r.width() - 44, 60),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, self.subtitle)


class RowButton(PaintButton):
    """A line of the Settings menu: title on the left, current value and arrow on the right."""

    def __init__(self, title: str, value: str = "") -> None:
        super().__init__()
        self.title, self.value = title, value
        self.setFixedHeight(68)
        self.setMinimumWidth(420)

    def paintEvent(self, _e) -> None:
        t = theme.cur()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        self.frame(p, r, 18, t.card)
        p.setFont(font(19, True))
        p.setPen(QColor(t.text))
        p.drawText(r.adjusted(22, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.title)
        p.setFont(font(16))
        p.setPen(QColor(t.muted))
        p.drawText(r.adjusted(0, 0, -52, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, self.value)
        p.drawPixmap(QPointF(r.right() - 40, r.center().y() - 11), theme.pixmap("next", t.muted, 22))




def zoom_buttons(view: AnnotView) -> list[QPushButton]:
    """Zoom out, zoom in, fit, rotate: the same four buttons on every page that shows a document."""
    specs = (("zoom_out", "Zoom out (-)", view.zoom_out), ("zoom_in", "Zoom in (+)", view.zoom_in),
             ("fit", "Fit the page (0)", view.fit), ("rotate", "Rotate 90 degrees (R)", view.rotate))
    out = []
    for icon, tip, fn in specs:
        b = mk("", icon, "icon", tip=tip)
        b.setMinimumSize(48, 44)
        b.clicked.connect(lambda _=False, f=fn: f())
        out.append(b)
    return out
