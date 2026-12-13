"""The remote / keyboard keys must click in the Qt interface."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6")

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from whiteboard.app.config import AppConfig
from whiteboard.app.qt_app import SmartBoardWindow
from whiteboard.common.types import ClickEvent, ClickKind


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

def test_settings_offer_calibration_start_and_stop_separately(window, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from whiteboard.app.pointer import DemoSetupError

    asked = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: asked.append(args[2]))

    def refuse() -> None:
        raise DemoSetupError("no calibration: run: python demo/calibrate_projector.py")

    monkeypatch.setattr(window.bridge, "start_camera", refuse)  # independent of this machine's files
    settings = window.pages["settings"]
    assert len({id(settings.calibration_button), id(settings.tracking_button), id(settings.stop_button)}) == 3
    window.start_camera()  # the message says what to do, the mouse pointer stays
    assert asked == ["no calibration: run: python demo/calibrate_projector.py"]
    assert settings.calibration_status.text() == "Camera: inactive"
    window.stop_camera()
    assert settings.calibration_status.text() == "Camera: inactive (mouse pointer)"
    assert not window.bridge.camera_active
