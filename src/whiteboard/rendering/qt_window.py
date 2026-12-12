"""The window that shows the board image (PyQt6). Subsystem 07.

It replaces the OpenCV window (``cv2.imshow``): same few methods (show, poll, fullscreen, close,
mouse position), so ``Renderer`` and the applications do not change. The picture is scaled to the
window with a smooth filter; for a perfectly sharp picture, give the board the size of the screen
(``board.width`` / ``board.height`` in ``config/default.yaml``) so that nothing is scaled at all.
"""

from __future__ import annotations

import numpy as np
from pathlib import Path

from numpy.typing import NDArray
from PyQt6.QtCore import QEventLoop, QRectF, Qt, QTimer
from PyQt6.QtGui import QGuiApplication, QImage, QPainter
from PyQt6.QtWidgets import QApplication, QWidget

from whiteboard.common.types import BoardSpec, Point

ESC = 27
_app: QApplication | None = None  # kept alive: Qt crashes if the application object is collected


def ensure_application() -> None:
    """Qt needs one application object (QApplication, because we open a widget)."""
    global _app
    if QGuiApplication.instance() is None:
        _app = QApplication([])


class BoardWindow(QWidget):
    """A window that shows one BGR frame, stretched to fill it (full screen: no black bars)."""

    def __init__(self, title: str, board: BoardSpec) -> None:
        ensure_application()
        super().__init__()
        self.board = board
        self.mouse_xy: Point | None = None
        self._image: QImage | None = None
        self._key = -1
        self._dropped: list[Path] = []
        self.setAcceptDrops(True)  # files dropped on the window (PDF, folders...)
        self.setWindowTitle(title)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        screen = QGuiApplication.primaryScreen()
        width, height = board.width, board.height
        if screen is not None:  # a normal window must fit on the screen
            avail = screen.availableGeometry()
            k = min(1.0, 0.92 * avail.width() / width, 0.92 * avail.height() / height)
            width, height = int(width * k), int(height * k)
        self.resize(width, height)

    # ------------------------------------------------------------------ display
    def set_frame(self, frame: NDArray[np.uint8]) -> None:
        h, w = frame.shape[:2]
        frame = np.ascontiguousarray(frame)
        self._image = QImage(frame.data, w, h, frame.strides[0], QImage.Format.Format_BGR888).copy()
        if not self.isVisible():
            self.show()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt name)
        if self._image is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(QRectF(self.rect()), self._image)

    # ------------------------------------------------------------------ events
    def _to_board(self, pos) -> Point:
        return (
            float(pos.x()) * self.board.width / max(1, self.width()),
            float(pos.y()) * self.board.height / max(1, self.height()),
        )

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        self.mouse_xy = self._to_board(event.position())

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.mouse_xy = self._to_board(event.position())

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self._dropped.append(Path(url.toLocalFile()))
        event.acceptProposedAction()

    def take_dropped(self) -> list[Path]:
        """The files dropped on the window since the last call."""
        dropped, self._dropped = self._dropped, []
        return dropped

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self._key = ESC
        elif event.text():
            self._key = ord(event.text()[0]) & 0xFF
        elif event.key() == Qt.Key.Key_Q:
            self._key = ord("q")

    def closeEvent(self, event) -> None:  # noqa: N802
        self._key = ESC  # closing the window quits the loop, like the quit key
        super().closeEvent(event)

    # ------------------------------------------------------------------ control
    def poll(self, delay_ms: int) -> int:
        """Handle the window events for ``delay_ms`` ms, then return the pressed key (or -1)."""
        loop = QEventLoop()
        QTimer.singleShot(max(1, delay_ms), loop.quit)
        loop.exec()
        key, self._key = self._key, -1
        return key

    def set_fullscreen(self, on: bool, monitor_index: int = 0) -> None:
        if on:
            screens = QGuiApplication.screens()
            if 0 <= monitor_index < len(screens):  # the projector, for example
                self.setScreen(screens[monitor_index])
                self.move(screens[monitor_index].geometry().topLeft())
            self.showFullScreen()
        else:
            self.showNormal()
