"""Interactive demo of the interface drawn with PyQt6 (prototype). No camera needed.

Usage (from the repository root):
    python demo/qt_demo.py                 # window: the mouse is the pointer
    python demo/qt_demo.py --fullscreen    # full screen (for the projector)

Mouse: left button = Next (left click), right button = Previous (right click).
Keys: n / p = left / right click at the pointer, f = full screen on / off, r = keep the 16:9 ratio\n(light bars on the sides) or fill the whole window, q or Esc = quit.

It is the same application logic as ``demo/ui_demo.py`` (``DemoApp``): only the window and the
drawing of the desktop and Draw screens change (PyQt6 instead of OpenCV). The other screens still use
the OpenCV drawing for now.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import QApplication, QWidget

from ui_demo import BOARD, DemoApp
from whiteboard.common.types import ClickKind, PointerSample
from whiteboard.rendering import Scene
from whiteboard.ui.qt_render import QtUIRenderer

import time


class QtDemoApp(DemoApp):
    """The demo application, but the interface layer is painted by Qt."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.qt = QtUIRenderer()

    def frame(self, xy: tuple[float, float] | None) -> np.ndarray:
        ui = self.ui
        pointer = PointerSample(time.monotonic(), True, None, xy, 1.0) if xy else None
        if self.drawing and xy and self.strokes and ui.content_area.contains(xy):
            self.strokes[-1][2].append((round(xy[0]), round(xy[1])))
        layer = self._content_layer()
        ui.set_lesson_page(self.lesson.index, self.lesson.count)
        if self.page_viewer is not None and ui.screen == "lesson":
            ui.set_zoom(self.page_viewer.zoom)
        elif self.image_viewer is not None and ui.screen == "images":
            ui.set_zoom(self.image_viewer.zoom)
        scene = Scene(
            layers=[layer] if layer is not None else [],
            overlays=[lambda f: self.qt.draw(ui, f, pointer), self._draw_ink],
        )
        return self.renderer.compose(scene, pointer)


class BoardWidget(QWidget):
    """Shows the board image, scaled to the window; the mouse is the pointer."""

    def __init__(self, app: QtDemoApp) -> None:
        super().__init__()
        self.app = app
        self.xy: tuple[float, float] | None = None
        self.image: QImage | None = None
        self.keep_ratio = False  # False: the picture fills the whole window (slightly stretched)
        self.setWindowTitle("Smart whiteboard - Qt demo")
        self.setMouseTracking(True)
        self.resize(BOARD.width, BOARD.height)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(30)

    def refresh(self) -> None:
        xy = self.xy or (BOARD.width / 2, BOARD.height / 2)
        frame = np.ascontiguousarray(self.app.frame(xy))
        h, w = frame.shape[:2]
        self.image = QImage(frame.data, w, h, frame.strides[0], QImage.Format.Format_BGR888).copy()
        self.update()

    # board <-> window coordinates (the picture keeps its ratio, black bars if needed)
    def _target(self) -> QRectF:
        if not self.keep_ratio:  # fill the whole window
            return QRectF(0, 0, self.width(), self.height())
        scale = min(self.width() / BOARD.width, self.height() / BOARD.height)
        w, h = BOARD.width * scale, BOARD.height * scale
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def _to_board(self, pos) -> tuple[float, float]:
        t = self._target()
        return (pos.x() - t.x()) * BOARD.width / t.width(), (pos.y() - t.y()) * BOARD.height / t.height()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(245, 248, 252))  # light bars (keep-ratio mode only)
        if self.image is not None:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(self._target(), self.image)

    def mouseMoveEvent(self, event) -> None:
        self.xy = self._to_board(event.position())

    def mousePressEvent(self, event) -> None:
        self.xy = self._to_board(event.position())
        kind = ClickKind.LEFT if event.button() == Qt.MouseButton.LeftButton else ClickKind.RIGHT
        self.app.click(kind, self.xy)

    def keyPressEvent(self, event) -> None:
        key = event.key()
        xy = self.xy or (BOARD.width / 2, BOARD.height / 2)
        if key in (Qt.Key.Key_Q, Qt.Key.Key_Escape):
            self.close()
        elif key == Qt.Key.Key_N:
            self.app.click(ClickKind.LEFT, xy)
        elif key == Qt.Key.Key_P:
            self.app.click(ClickKind.RIGHT, xy)
        elif key == Qt.Key.Key_R:
            self.keep_ratio = not self.keep_ratio
        elif key == Qt.Key.Key_F:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--log", action="store_true", help="print the actions in the terminal")
    args = parser.parse_args()
    qt_app = QApplication(sys.argv)
    widget = BoardWidget(QtDemoApp(log=args.log))
    widget.showFullScreen() if args.fullscreen else widget.show()
    sys.exit(qt_app.exec())


if __name__ == "__main__":
    main()
