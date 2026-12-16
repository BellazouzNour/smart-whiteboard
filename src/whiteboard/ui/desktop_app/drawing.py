from __future__ import annotations

from PyQt6.QtGui import QFontMetrics

from whiteboard.drawing import Pen
from whiteboard.drawing.primitives import ellipse_points, smooth_polyline

from PyQt6.QtGui import QFontMetrics
from .common import *
from .primitives import Affine, shrink, view_bgra, view_page
from .sources import Surface


def text_pixels(text: str, px: int, color: QColor) -> np.ndarray:
    """A text box as premultiplied BGRA pixels (the letters are rendered by Qt)."""
    f = QFont()
    f.setPixelSize(px)
    metrics = QFontMetrics(f)
    w, h = metrics.horizontalAdvance(text) + 8, metrics.height() + 4
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setFont(f)
    p.setPen(color)
    p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, text)
    p.end()
    return view_bgra(img).copy()


# ============================================================================= 2. the page view
class AnnotView(QWidget):
    """Shows one Surface, lets the user zoom, move, rotate and draw on it.

    Tools:  view (zoom / move), pen, marker, eraser, line, rect, triangle, ellipse.

    Drawing works with a mouse drag AND with the two-button remote (which cannot drag):
      * press, move, release  ........ the stroke follows the pointer and ends on release;
      * click, move, click ........... the first click starts the stroke (or the first corner of a
                                       shape), the second click ends it.
    The right button ("Previous" on the remote) cancels the stroke in progress, or undoes.
    In the "view" tool: left click zooms in at the pointer, right click zooms out, drag moves.
    """

    zoomChanged = pyqtSignal(float)
    stepRequested = pyqtSignal(int)  # +1 next page, -1 previous page (presentation, wheel)
    inkEdited = pyqtSignal()
    pressed = pyqtSignal()

    FREE = ("pen", "marker", "eraser")
    SHAPES = ("line", "rect", "triangle", "ellipse")

    def __init__(self) -> None:
        super().__init__()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setMinimumSize(320, 220)
        self.surface: Surface | None = None
        self.zoom = 1.0  # 1.0 = the whole page fits in the view
        self.pan = QPointF(0, 0)  # shift of the page, in view pixels
        self.rotation = 0  # 0, 90, 180, 270
        self.tool = "pen"
        self.color = QColor(PALETTE[0])
        self.pen_size = SIZES[1]
        self.zoom_step = 1.5
        self.max_zoom = 8.0
        self.allow_zoom = True
        self.wheel_pages = False  # mouse wheel changes page when the page is not zoomed
        self.presenting = False
        self.placeholder = ""
        self.badge = ""  # small text in the corner while presenting ("3 / 24")
        self.hits: list[tuple[QRectF, bool]] = []  # search results on this page (rect, is current)
        self.surround = QColor(theme.cur().surround)
        self._toast = ""
        self._hover: QPointF | None = None
        self._panning = False
        self._pan_from = QPointF()
        self._pan_start = QPointF()
        self._moved = False
        self._cache: dict = {}  # resampled layers
        self._editor: KbEdit | None = None  # text box being typed
        self._reset_stroke()

    # ------------------------------------------------------------------ public actions
    def set_surface(self, surface: Surface | None, rotation: int | None = None) -> None:
        self._drop_editor()
        self._reset_stroke()
        self.surface = surface
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        if rotation is not None:
            self.rotation = rotation
        self.hits = []
        self.zoomChanged.emit(self.zoom)
        self.update()

    def zoom_in(self, at: QPointF | None = None) -> None:
        self.set_zoom(self.zoom * self.zoom_step, at)

    def zoom_out(self, at: QPointF | None = None) -> None:
        self.set_zoom(self.zoom / self.zoom_step, at)

    def set_zoom(self, zoom: float, at: QPointF | None = None) -> None:
        """Zoom keeping the page point under ``at`` (view pixels) where it is."""
        if self.surface is None:
            return
        zoom = min(max(zoom, 1.0), self.max_zoom)
        at = at or QPointF(self.width() / 2, self.height() / 2)
        page_pt = self._to_page(at)
        self.zoom = zoom
        mx, my = self._tf(QPointF(0, 0)).map(page_pt.x(), page_pt.y())
        self.pan = at - QPointF(mx, my)
        self._clamp()
        self.update()
        self.zoomChanged.emit(self.zoom)

    def fit(self) -> None:
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self.update()
        self.zoomChanged.emit(self.zoom)

    def rotate(self) -> None:
        self.rotation = (self.rotation + 90) % 360
        self.fit()

    def focus_rect(self, rect: QRectF) -> None:
        """Bring a rectangle of the page (e.g. a search result) to the middle when zoomed."""
        if self.surface is None or self.zoom <= 1.001:
            return
        q = QPointF(*self._tf(QPointF(0, 0)).map(rect.center().x(), rect.center().y()))
        self.pan = QPointF(self.width() / 2, self.height() / 2) - q
        self._clamp()
        self.update()

    def undo(self) -> None:
        if self._active:
            self._cancel()
        elif self.surface and self.surface.undo():
            self.inkEdited.emit()
        self.update()

    def redo(self) -> None:
        if self.surface and self.surface.redo():
            self.inkEdited.emit()
        self.update()

    def clear_ink(self) -> None:
        self._reset_stroke()
        if self.surface and self.surface.clear():
            self.inkEdited.emit()
        self.update()

    def toast(self, text: str, ms: int = 2400) -> None:
        self._toast = text
        self.update()
        QTimer.singleShot(ms, self._end_toast)

    def _end_toast(self) -> None:
        self._toast = ""
        self.update()

    # ------------------------------------------------------------------ text boxes and pictures
    @property
    def cursor_shape(self) -> str:
        """Which pointer to show over this page: arrow, ring (drawing) or zoom."""
        if self.surface is None or self.presenting or self.tool in ("select", "text"):
            return "arrow"
        if self.tool == "view":
            return "zoom" if self.allow_zoom else "arrow"
        return "ring"

    def insert_picture(self, img: QImage) -> None:
        """Put an image in the middle of the page, at most half of its size."""
        if self.surface is None:
            return
        self._reset_stroke()
        base = self.surface.base
        img = shrink(img, base.width() // 2, base.height() // 2)
        self.surface.ensure_canvas().add_picture(
            view_bgra(img).copy(), (base.width() - img.width()) / 2, (base.height() - img.height()) / 2)
        self.update()

    def _ask_text(self, pos: QPointF, page_pt: QPointF) -> None:
        self._drop_editor()
        edit = self._editor = KbEdit("abc")
        edit.setParent(self)
        edit.setPlaceholderText("Type, then OK")
        edit.setGeometry(int(max(0, min(pos.x(), self.width() - 320))), int(min(pos.y(), self.height() * 0.3)), 320, 44)
        edit.returnPressed.connect(lambda: self._add_text(page_pt))
        edit.show()
        self.window().keyboard.open(edit, "abc")

    def _add_text(self, page_pt: QPointF) -> None:
        text = self._editor.text().strip()
        self._drop_editor()
        if text and self.surface is not None:
            px = max(8, round((18 + self.pen_size * 3) / self._scale()))
            pixels = text_pixels(text, px, self.color)
            self.surface.ensure_canvas().add_picture(pixels, page_pt.x(), page_pt.y() - pixels.shape[0] / 2)
            self.update()

    def _drop_editor(self) -> None:
        if self._editor is not None:
            self.window().keyboard.hide()
            self._editor.hide()
            self._editor.deleteLater()
            self._editor = None

    def hideEvent(self, e) -> None:
        self._drop_editor()
        super().hideEvent(e)

    # ------------------------------------------------------------------ geometry
    def _rotated_size(self) -> tuple[int, int]:
        s = self.surface.size()
        return (s.height(), s.width()) if self.rotation % 180 else (s.width(), s.height())

    def _scale(self) -> float:
        rw, rh = self._rotated_size()
        fit = min(self.width() / rw, self.height() / rh) * (1.0 if self.presenting else 0.97)
        return fit * self.zoom

    def _tf(self, pan: QPointF | None = None) -> Affine:
        """Page pixels -> view pixels: translate(centre + pan) . rotate . scale . translate(-page centre).

        Built with our own 3x3 matrices (primitives.Affine); Qt only receives the result to display the page.
        """
        pan = self.pan if pan is None else pan
        s = self.surface.size()
        k = self._scale()
        return (Affine.translation(self.width() / 2 + pan.x(), self.height() / 2 + pan.y())
                @ Affine.rotation(self.rotation) @ Affine.scaling(k, k)
                @ Affine.translation(-s.width() / 2, -s.height() / 2))

    def _to_page(self, p: QPointF) -> QPointF:
        """View pixels -> page pixels (inverse matrix)."""
        return QPointF(*self._tf().inverse().map(p.x(), p.y()))

    def _clamp(self) -> None:
        """Keep the page from leaving the view: no shift while it is smaller than the view."""
        if self.surface is None:
            return
        rw, rh = self._rotated_size()
        sc = self._scale()
        mx = max(0.0, (rw * sc - self.width()) / 2)
        my = max(0.0, (rh * sc - self.height()) / 2)
        self.pan = QPointF(min(max(self.pan.x(), -mx), mx), min(max(self.pan.y(), -my), my))

    def resizeEvent(self, e) -> None:
        self._clamp()
        super().resizeEvent(e)

    # ------------------------------------------------------------------ drawing styles
    def _style(self) -> tuple[QColor, float]:
        """Colour and width (in view pixels) of the current tool."""
        if self.tool == "marker":
            c = QColor(self.color)
            c.setAlpha(105)
            return c, max(16.0, self.pen_size * 2.6)
        if self.tool == "eraser":
            return QColor("black"), self.pen_size * 3 + 10
        return QColor(self.color), float(self.pen_size)

    def _pen(self) -> Pen:
        """The current tool as a pen of the drawing subsystem (thickness in page pixels)."""
        c, width = self._style()
        return Pen((c.blue(), c.green(), c.red()), max(1, round(width / self._scale())),
                   c.alpha() / 255.0, self.tool == "eraser")

    def _shape_points(self) -> list[tuple[float, float]]:
        """The outline of the shape being drawn, as one polyline of page points."""
        start, end = self._start, self._end
        x0, x1 = sorted((start.x(), end.x()))
        y0, y1 = sorted((start.y(), end.y()))
        if self.tool == "line":
            return [(start.x(), start.y()), (end.x(), end.y())]
        if self.tool == "rect":
            return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        if self.tool == "triangle":
            return [((x0 + x1) / 2, y0), (x1, y1), (x0, y1), ((x0 + x1) / 2, y0)]
        return ellipse_points((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2)

    def _draw_layer(self, p: QPainter, img: QImage, fast: bool, version: int = 0) -> None:
        """Show one page layer, resampled by our own code (zoom and rotation)."""
        k = self._scale()
        rw, rh = self._rotated_size()
        x0 = self.width() / 2 + self.pan.x() - rw * k / 2
        y0 = self.height() / 2 + self.pan.y() - rh * k / 2
        method = "nearest" if fast else "bilinear"
        slot = "ink" if version else "page"  # one cached picture per layer
        key = (img.cacheKey(), version, self.rotation, k, x0, y0, self.width(), self.height(), method)
        cached = self._cache.get(slot)
        if cached is None or cached[0] != key:
            ptr = img.constBits()
            ptr.setsize(img.sizeInBytes())
            page = np.frombuffer(ptr, np.uint8).reshape(img.height(), img.width(), 4)
            part = view_page(page, self.rotation, k, x0, y0, self.width(), self.height(), method)
            if part is None:
                return
            left, top, px = part
            out = QImage(px.data, px.shape[1], px.shape[0], 4 * px.shape[1], img.format()).copy()
            cached = self._cache[slot] = (key, left, top, out)
        p.drawImage(cached[1], cached[2], cached[3])

    # ------------------------------------------------------------------ painting
    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        t = theme.cur()
        p.fillRect(self.rect(), self.surround)
        if self.surface is None:
            if self.placeholder:
                f = QFont()
                f.setPixelSize(20)
                p.setFont(f)
                p.setPen(QColor(t.muted))
                p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.placeholder)
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        base = self.surface.base
        tf = self._tf()
        self._draw_layer(p, base, self._panning)
        if self.surface.canvas is not None:
            self._draw_layer(p, self.surface.ink, self._panning or self._active, self.surface.canvas.version)
        p.setTransform(QTransform(*tf.as_tuple()))  # search highlights only
        for rect, current in self.hits:  # search results
            p.fillRect(rect, QColor(255, 120, 0, 150) if current else QColor(255, 214, 0, 115))
        p.resetTransform()
        if not self.presenting:
            p.setPen(QPen(QColor(t.border), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            corners = [QPointF(*tf.map(x, y)) for x, y in ((0, 0), (base.width(), 0), (base.width(), base.height()), (0, base.height()))]
            p.drawPolygon(QPolygonF(corners))
        if self.tool == "eraser" and self._hover is not None and not self.presenting:
            p.setPen(QPen(QColor(t.accent), 2))
            r = self._style()[1] / 2
            p.drawEllipse(self._hover, r, r)
        if self._active and self._sticky:
            self._pill(p, "Drawing - click again to finish, right click to cancel", self.width() / 2, 14)
        if self._toast:
            self._pill(p, self._toast, self.width() / 2, 14)
        if self.presenting and self.badge:
            self._pill(p, self.badge, self.width() - 70, self.height() - 52)

    def _pill(self, p: QPainter, text: str, cx: float, y: float) -> None:
        f = QFont()
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        w = p.fontMetrics().horizontalAdvance(text) + 32
        r = QRectF(cx - w / 2, y, w, 34)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(20, 32, 54, 215))
        p.drawRoundedRect(r, 17, 17)
        p.setPen(QColor("white"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)

    # ------------------------------------------------------------------ strokes
    def _reset_stroke(self) -> None:
        if self.surface is not None and self.surface.canvas is not None:
            self.surface.canvas.cancel()  # does nothing after a finished stroke
        self._active = False  # a stroke or a shape is in progress
        self._sticky = False  # it was started by a click: the next click ends it
        self._pts: list[QPointF] = []
        self._start: QPointF | None = None
        self._end: QPointF | None = None
        self._press = QPointF()
        self._far = 0.0  # furthest the pointer went from the press point

    def _begin(self, pos: QPointF) -> None:
        pt = self._to_page(pos)
        self._reset_stroke()
        if self.tool == "text":
            self._ask_text(pos, pt)
            return
        if self.tool == "select":
            canvas = self.surface.canvas
            if canvas is None or not canvas.begin_move(pt.x(), pt.y()):
                return
            self._active, self._press, self._start = True, QPointF(pos), pt
            self.update()
            return
        if self.tool == "eraser" and self.surface.canvas is None:
            return  # nothing to erase
        self._active = True
        self._press = QPointF(pos)
        self._pts = [pt]
        self._start = self._end = pt
        self.surface.ensure_canvas().begin_stroke(self._pen(), (pt.x(), pt.y()))
        self.update()

    def _move(self, pos: QPointF) -> None:
        pt = self._to_page(pos)
        self._far = max(self._far, (pos - self._press).manhattanLength())
        if self.tool == "select":
            self.surface.canvas.move_by(pt.x() - self._start.x(), pt.y() - self._start.y())
        elif self.tool in self.SHAPES:
            self._end = pt
            self.surface.canvas.set_points(self._shape_points())
        elif (pt - self._pts[-1]).manhattanLength() * self._scale() >= 1.5:
            self._pts.append(pt)
            self.surface.canvas.add_point((pt.x(), pt.y()))
        self.update()

    def _commit(self, pos: QPointF | None = None) -> None:
        if pos is not None:
            self._move(pos)
        canvas = self.surface.canvas
        if self.tool == "select":
            canvas.end_move()
        elif self.tool in self.SHAPES and (self._end - self._start).manhattanLength() * self._scale() < 4:
            canvas.cancel()  # too small to be a shape
        else:
            if self.tool in ("pen", "marker"):  # final stroke: smoothed with Bezier curves
                canvas.set_points(smooth_polyline([(q.x(), q.y()) for q in self._pts]))
            canvas.end_stroke()
        self._reset_stroke()
        self.inkEdited.emit()
        self.update()

    def _cancel(self) -> None:
        self._reset_stroke()
        self.update()

    def _outside_page(self, pos: QPointF) -> bool:
        """True when the view point `pos` is not on the page itself."""
        p, s = self._to_page(pos), self.surface.size()
        return not (0 <= p.x() <= s.width() and 0 <= p.y() <= s.height())

    # ------------------------------------------------------------------ mouse
    def mousePressEvent(self, e) -> None:
        self.pressed.emit()
        if self.surface is None:
            return
        self.setFocus()
        pos, btn = e.position(), e.button()
        if self.presenting:  # the remote: left = next, right = previous
            if btn == Qt.MouseButton.LeftButton:
                self.stepRequested.emit(1)
            elif btn == Qt.MouseButton.RightButton:
                self.stepRequested.emit(-1)
            return
        if self.wheel_pages and not self._active and self._editor is None and self._outside_page(pos):
            # course viewer: a click BESIDE the page turns the page (left = next, right = previous)
            if btn == Qt.MouseButton.LeftButton:
                self.stepRequested.emit(1)
            elif btn == Qt.MouseButton.RightButton:
                self.stepRequested.emit(-1)
            return
        if self.tool == "view":
            if btn == Qt.MouseButton.LeftButton:
                self._panning, self._moved = True, False
                self._pan_from, self._pan_start = QPointF(pos), QPointF(self.pan)
            elif btn == Qt.MouseButton.RightButton and self.allow_zoom:
                self.zoom_out(pos)
            return
        if btn == Qt.MouseButton.RightButton:
            if self._editor is not None:
                self._drop_editor()
            else:
                self._cancel() if self._active else self.undo()
        elif btn == Qt.MouseButton.LeftButton:
            if self._active and self._sticky:
                self._commit(pos)  # second click: finish
            elif not self._active:
                self._begin(pos)

    def mouseMoveEvent(self, e) -> None:
        pos = e.position()
        self._hover = QPointF(pos)
        if self.surface is None:
            return
        if self._panning:
            d = pos - self._pan_from
            if d.manhattanLength() > DRAG_PX:
                self._moved = True
            if self._moved:
                self.pan = self._pan_start + d
                self._clamp()
            self.update()
        elif self._active:
            self._move(pos)
        elif self.tool == "eraser":
            self.update()

    def mouseReleaseEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton or self.surface is None:
            return
        pos = e.position()
        if self._panning:
            self._panning = False
            if not self._moved and self.allow_zoom:
                self.zoom_in(pos)  # a click, not a drag
            return
        if self._active and not self._sticky:
            self._move(pos)
            if self._far > DRAG_PX:
                self._commit()  # it was a drag: the stroke ends here
            else:
                self._sticky = True  # it was a click: the stroke goes on until the next click
                self.update()

    def leaveEvent(self, _e) -> None:
        self._hover = None
        self.update()

    def wheelEvent(self, e) -> None:
        dy = e.angleDelta().y()
        if self.surface is None or not dy:
            return
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier and self.allow_zoom:
            (self.zoom_in if dy > 0 else self.zoom_out)(e.position())
        elif self.presenting or (self.wheel_pages and self.zoom <= 1.001):
            self.stepRequested.emit(-1 if dy > 0 else 1)
        elif self.zoom > 1.001:
            self.pan = QPointF(self.pan.x(), self.pan.y() + dy / 2)
            self._clamp()
            self.update()


