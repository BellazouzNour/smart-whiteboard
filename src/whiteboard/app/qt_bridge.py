"""Connects the main project (camera, hand, remote) to the Qt interface (subsystem 10).

Nothing is redefined here: the pointer comes from ``demo_sources.build_demo_pointer``, the keys
from ``build_input_source`` and they become clicks with ``ClickGenerator``. This module only
turns those clicks into Qt mouse events and, in projection mode, sends the pre-warped image of
the interface to the projector.
"""
from __future__ import annotations

import time
from dataclasses import replace
from functools import partial

import numpy as np
from PyQt6.QtCore import QEvent, QObject, QPoint, QPointF, Qt, QTimer
from PyQt6.QtGui import (
    QContextMenuEvent,
    QCursor,
    QImage,
    QMouseEvent,
    QPainter,
    QPixmap,
)
from PyQt6.QtWidgets import QApplication, QLabel

from whiteboard.common.types import ClickEvent, ClickKind, PointerSample
from whiteboard.input import ClickGenerator, RawKeyEvent, WindowKeyboardInput

from .config import AppConfig
from .startup import build_input_source

QT_KEY_NAMES = {Qt.Key.Key_PageDown: "page_down", Qt.Key.Key_PageUp: "page_up"}


class QtBridge(QObject):
    def __init__(self, window, config: AppConfig) -> None:
        super().__init__(window)
        self.window, self.config = window, config
        self._use_keys(config)
        self._initial_config = config  # keys to restore when the camera stops
        self._window_keys: list[RawKeyEvent] = []  # keys read by Qt (keyboard backend)
        # camera mode (started by start_camera)
        self._source = None
        self._warp = None
        self._latest: PointerSample | None = None
        self.stuck = False  # the camera could not be released
        self._projector: QLabel | None = None
        QApplication.instance().installEventFilter(self)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.poll)
        self._timer.start(16)
        self._projection_timer = QTimer(self)
        self._projection_timer.timeout.connect(self._project)

    # ------------------------------------------------------------------ keys
    def _use_keys(self, config: AppConfig) -> None:
        """Choose the keys: n / p of the keyboard, or the presentation remote."""
        source = build_input_source(config)
        if getattr(self, "input", None) is not None:
            self.input.close()
        self.config, self.input = config, source
        self.clicks = ClickGenerator(config.active_bindings)
        bindings = config.active_bindings
        self._bound = {str(bindings.left_click).lower(), str(bindings.right_click).lower()}

    def eventFilter(self, obj, event) -> bool:
        kind = event.type()
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease) or not obj.isWindowType():
            return False
        name = QT_KEY_NAMES.get(event.key(), event.text().lower())
        if name not in self._bound:
            return False
        if self.config.resolved_backend == "keyboard":
            if not event.isAutoRepeat():
                self._window_keys.append(RawKeyEvent(name, kind == QEvent.Type.KeyPress, time.monotonic()))
        return True  # remote: the global listener already has it, do not act twice

    # ------------------------------------------------------------------ camera
    def start_camera(self) -> None:
        """Camera + hand tracker (raises DemoSetupError with a message for the user)."""
        from .demo_sources import build_demo_pointer

        self.stop_camera()
        config = self.config if self.config.mode == "demo" else replace(self.config, mode="demo")
        # Build the camera first: if it fails, the keys stay as they were.
        source, self._warp = build_demo_pointer(config)
        try:
            self._use_keys(config)  # camera started from the interface: use the remote too
        except Exception:
            source.close()
            raise
        self._source = source
        if self.config.calibration.projector_file is not None:
            self._open_projector()

    def stop_camera(self) -> None:
        if self._source is not None:
            self._source.close()
            self.stuck = getattr(self._source, "stuck", False)
            self._source = None
        self._latest = None
        self._projection_timer.stop()
        if self._projector is not None:
            self._projector.close()
            self._projector = None
        if self.config is not self._initial_config:  # back to the keys used before
            self._use_keys(self._initial_config)

    @property
    def camera_active(self) -> bool:
        return self._source is not None

    # ------------------------------------------------------------------ pointer and clicks
    def _local_to_board(self, p: QPoint) -> tuple[float, float]:
        board = self.config.board
        return (p.x() * board.width / max(self.window.width(), 1),
                p.y() * board.height / max(self.window.height(), 1))

    def _board_to_local(self, xy) -> QPoint:
        board = self.config.board
        return QPoint(round(xy[0] * self.window.width() / board.width),
                      round(xy[1] * self.window.height() / board.height))

    def current_pointer(self) -> PointerSample:
        if self.camera_active:
            return self._latest or PointerSample(time.monotonic(), False, None, None, 0.0)
        local = self.window.mapFromGlobal(QCursor.pos())  # dev mode: the mouse
        return PointerSample(time.monotonic(), True, None, self._local_to_board(local), 1.0)

    def poll(self) -> None:
        if self.camera_active:
            try:
                self._latest = self._source.sample()  # never blocks
                if self._source.finished:
                    raise RuntimeError("the camera stopped")
            except Exception as error:  # shown to the user
                self.stop_camera()
                self.window.set_status(f"Camera stopped: {error}")
        pointer = self.current_pointer()
        overlay = self.window.pointer
        if pointer.visible and pointer.board_xy is not None:
            local = self._board_to_local(pointer.board_xy)
            if overlay.radius:
                under = self.window.childAt(local)
                overlay.set_shape(getattr(under, "cursor_shape", "arrow"))
                overlay.show()
                overlay.move(local.x() - overlay.width() // 2, local.y() - overlay.height() // 2)
                overlay.raise_()
            if self.camera_active:  # lets a stroke follow the hand, even with the ring "Off"
                self._send(QEvent.Type.MouseMove, local, Qt.MouseButton.NoButton)
        else:
            overlay.hide()
        self.clicks.observe(pointer)
        events = self.input.poll()
        if isinstance(self.input, WindowKeyboardInput):
            events, self._window_keys = self._window_keys, []
        for event in events:
            click = self.clicks.translate(event, pointer)
            if click is not None:
                # Deferred: a menu or dialog opened by the click must not freeze this timer.
                QTimer.singleShot(0, partial(self.click, click))

    def click(self, click: ClickEvent) -> None:
        left = click.kind == ClickKind.LEFT
        button = Qt.MouseButton.LeftButton if left else Qt.MouseButton.RightButton
        local = self._board_to_local(click.board_xy)
        self.window.pointer.flash("left" if left else "right")
        target = self._send(QEvent.Type.MouseButtonPress, local, button)
        self._send(QEvent.Type.MouseButtonRelease, local, button, target)
        if not left:  # Qt does not create the context menu event for a synthetic click
            where = self.window.mapToGlobal(local)
            menu = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, target.mapFromGlobal(where), where)
            QApplication.sendEvent(target, menu)

    def _send(self, kind, local: QPoint, button, target=None):
        """Deliver a mouse event to the widget under the point (menus and dialogs first)."""
        where = self.window.mapToGlobal(local)
        if target is None:
            top = QApplication.activePopupWidget() or QApplication.activeModalWidget() or self.window
            target = top.childAt(top.mapFromGlobal(where)) or top
        held = button if kind == QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton
        event = QMouseEvent(kind, QPointF(target.mapFromGlobal(where)), QPointF(where), button, held,
                            Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(target, event)
        return target

    # ------------------------------------------------------------------ projector
    def _open_projector(self) -> None:
        screens = QApplication.screens()
        index = self.config.render.monitor_index or (1 if len(screens) > 1 else 0)
        screen = screens[min(index, len(screens) - 1)]
        self._projector = QLabel()
        self._projector.setWindowTitle("SmartBoard projection")
        self._projector.setScaledContents(True)
        self._projector.setGeometry(screen.geometry())
        self._projector.showFullScreen()
        self.window.activateWindow()
        self._projection_timer.start(40)

    def _project(self) -> None:
        picture = self.window.grab()
        extra = QApplication.activePopupWidget() or QApplication.activeModalWidget()
        if extra is not None:  # menus and dialogs are separate windows
            painter = QPainter(picture)
            painter.drawPixmap(self.window.mapFromGlobal(extra.mapToGlobal(QPoint(0, 0))), extra.grab())
            painter.end()
        image = picture.toImage().convertToFormat(QImage.Format.Format_BGR888)
        ptr = image.constBits()
        ptr.setsize(image.sizeInBytes())
        rows = np.frombuffer(ptr, np.uint8).reshape(image.height(), image.bytesPerLine())
        frame = np.ascontiguousarray(rows[:, : image.width() * 3].reshape(image.height(), image.width(), 3))
        out = self._warp(frame)  # main project: warp_for_projector
        h, w = out.shape[:2]
        shown = QImage(out.data, w, h, 3 * w, QImage.Format.Format_BGR888)
        self._projector.setPixmap(QPixmap.fromImage(shown))

    def close(self) -> None:
        self._timer.stop()
        self.stop_camera()
        self.input.close()