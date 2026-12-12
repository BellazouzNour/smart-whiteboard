"""The remote / keyboard keys must click in the Qt interface."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6")

from PyQt6.QtCore import QEvent, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from whiteboard.app.config import AppConfig  # noqa: E402
from whiteboard.app.qt_app import SmartBoardWindow  # noqa: E402
from whiteboard.common.types import ClickEvent, ClickKind  # noqa: E402


@pytest.fixture
def window():
    app = QApplication.instance() or QApplication([])
    w = SmartBoardWindow(AppConfig())  # default settings, not the ones of this computer
    w.resize(1280, 720)
    w.show()
    app.processEvents()
    yield w
    w.close()


def center_on_board(window, widget):
    p = widget.mapTo(window, widget.rect().center())
    return window.bridge._local_to_board(p)


def test_left_click_presses_a_button_at_the_pointer(window):
    button = window.nav["draw"]
    window.bridge.click(ClickEvent(ClickKind.LEFT, center_on_board(window, button), 0.0))
    assert window.stack.currentWidget() is window.pages["draw"]


def test_n_key_clicks_where_the_pointer_is(window, monkeypatch):
    bridge = window.bridge
    target = center_on_board(window, window.nav["images"])
    sample = bridge.current_pointer()
    monkeypatch.setattr(bridge, "current_pointer",
                        lambda: type(sample)(sample.timestamp, True, None, target, 1.0))
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QApplication.sendEvent(window.windowHandle(),
                               QKeyEvent(kind, Qt.Key.Key_N, Qt.KeyboardModifier.NoModifier, "n"))
    bridge.poll()
    QTest.qWait(100)  # the click is delivered just after poll()
    assert window.stack.currentWidget() is window.pages["images"]