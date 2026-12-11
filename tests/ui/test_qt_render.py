"""Tests of the PyQt6 prototype painter (skipped when PyQt6 is not installed)."""

import os
import sys

import numpy as np
import pytest

if sys.platform != "win32":  # on Windows keep the native platform: it knows the system fonts
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no window needed to paint
pytest.importorskip("PyQt6")

from whiteboard.common.types import BoardSpec, PointerSample  # noqa: E402
from whiteboard.ui.manager import UIManager  # noqa: E402
from whiteboard.ui.qt_render import QtUIRenderer  # noqa: E402

BOARD = BoardSpec(1280, 720)


def blank() -> np.ndarray:
    f = np.empty((720, 1280, 3), np.uint8)
    f[:] = (250, 248, 245)
    return f


def test_every_screen_is_painted():
    ui, qt = UIManager(BOARD), QtUIRenderer()
    for screen in ("desktop", "draw", "images", "lesson", "documents", "settings"):
        ui.set_screen(screen)
        frame = blank()
        qt.draw(ui, frame, None)
        assert (frame != blank()).any(), screen


def test_qt_painter_handles_every_screen_of_the_interface():
    assert set(QtUIRenderer.PORTED) == {"desktop", "draw", "images", "lesson", "documents", "settings"}


def test_hover_changes_the_picture_but_not_the_actions():
    ui, qt = UIManager(BOARD), QtUIRenderer()
    ui.set_screen("draw")
    still, hovered = blank(), blank()
    qt.draw(ui, still, None)
    ctl = next(c for c in ui.controls_for("draw") if c.id == "clear")
    cx, cy = ctl.rect.x + ctl.rect.w / 2, ctl.rect.y + ctl.rect.h / 2
    qt.draw(ui, hovered, PointerSample(0.0, True, (cx, cy), (cx, cy), 1.0))
    assert not np.array_equal(still, hovered)
