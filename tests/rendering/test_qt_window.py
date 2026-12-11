"""Tests of the PyQt6 window of the Renderer (skipped without PyQt6; no screen needed)."""

import os
import sys

import numpy as np
import pytest

if sys.platform != "win32":  # on Windows keep the native platform: it knows the system fonts
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6")

from PyQt6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QMouseEvent  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from whiteboard.common.types import BoardSpec  # noqa: E402
from whiteboard.rendering import RenderConfig, Renderer  # noqa: E402

BOARD = BoardSpec(640, 360)


def make_renderer() -> Renderer:
    r = Renderer(BOARD, RenderConfig())
    r.show(np.full((360, 640, 3), 200, np.uint8))
    return r


def test_mouse_position_is_given_in_board_units():
    r = make_renderer()
    win = r._window
    # the middle of the window is the middle of the board, whatever the window size
    win.mouseMoveEvent(
        QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(win.width() / 2, win.height() / 2),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    x, y = r.mouse_position
    assert abs(x - BOARD.width / 2) < 2 and abs(y - BOARD.height / 2) < 2
    r.close()


def test_pressed_keys_and_window_close_are_returned_by_poll():
    r = make_renderer()
    QTest.keyClick(r._window, Qt.Key.Key_N)
    assert r.poll(10) == ord("n")
    QTest.keyClick(r._window, Qt.Key.Key_Escape)
    assert r.poll(10) == 27
    assert r.poll(10) == -1  # nothing pressed
    r.close()


def test_fullscreen_and_double_close():
    r = make_renderer()
    r.set_fullscreen(True)
    assert r._window.isFullScreen()
    r.close()
    r.close()
