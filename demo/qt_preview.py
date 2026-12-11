"""Render the desktop and the Draw window with PyQt6 and save them as PNG files.

    set PYTHONPATH=src
    python demo/qt_preview.py        # writes qt_preview/desktop.png and qt_preview/draw.png

(No window is opened, so it also works with ``opencv-python-headless``.)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

if sys.platform != "win32":  # on Windows keep the native platform: it knows the system fonts
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no window needed to paint

import cv2
import numpy as np

from whiteboard.common.types import BoardSpec, PointerSample
from whiteboard.rendering.renderer import RenderConfig, draw_pointer
from whiteboard.ui.manager import UIManager
from whiteboard.ui.qt_render import QtUIRenderer


def main() -> None:
    board, cfg = BoardSpec(1280, 720), RenderConfig()
    ui, qt = UIManager(board), QtUIRenderer()
    out = Path("qt_preview")
    out.mkdir(exist_ok=True)
    for screen, xy in (("desktop", (300.0, 230.0)), ("draw", (100.0, 440.0))):
        ui.set_screen(screen)
        frame = np.empty((board.height, board.width, 3), np.uint8)
        frame[:] = cfg.background
        qt.draw(ui, frame, PointerSample(0.0, True, xy, xy, 1.0))
        draw_pointer(frame, xy, True, cfg)
        cv2.imwrite(str(out / f"{screen}.png"), frame)
        print("saved", out / f"{screen}.png")


if __name__ == "__main__":
    main()
