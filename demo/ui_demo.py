"""Runnable demo of the UI subsystem (08) on top of the renderer (07). No hardware needed.

Usage (from the repository root):
    python demo/ui_demo.py                     # window, the mouse is the pointer
    python demo/ui_demo.py --snapshot out.png  # save one frame, no window (headless)

Keys in the window (dev mode, as in docs/ARCHITECTURE.md):
    n = left click at the pointer,  p = right click (back one level),  q or ESC = quit.
The last actions returned by the menu are printed at the bottom of the screen.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from whiteboard.common.drawing import draw_text, vertical_gradient
from whiteboard.common.types import BoardSpec, ClickEvent, ClickKind, PointerSample
from whiteboard.rendering import Renderer, Scene
from whiteboard.ui import UIManager

BOARD = BoardSpec()
LOG_LINES = 3
BG_TOP = (52, 36, 24)  # BGR: deep navy, darker at the bottom
BG_BOTTOM = (24, 16, 10)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--snapshot", type=Path, help="save one frame to this PNG and exit"
    )
    parser.add_argument(
        "--main", action="store_true", help="with --snapshot: show the main menu"
    )
    args = parser.parse_args()

    ui = UIManager(BOARD)
    renderer = Renderer(BOARD)
    log: list[str] = []

    def overlay_ui(frame) -> None:
        ui.draw(frame, pointer)
        for i, line in enumerate(log[-LOG_LINES:]):
            draw_text(
                frame, line, (20, BOARD.height - 100 + 28 * i), 0.7, (0, 255, 0), 1
            )

    pointer: PointerSample | None = None
    background = vertical_gradient(BOARD.width, BOARD.height, BG_TOP, BG_BOTTOM)
    scene = Scene(layers=[background], overlays=[overlay_ui])

    if args.snapshot is not None:
        import cv2

        if args.main:  # main menu, hovering over "Images"
            target = ui.menu.layout()["images"]
            log.append("main menu")
        else:  # open the Draw submenu, then hover over "Red pen"
            draw_rect = ui.menu.layout()["draw"]
            ui.handle_click(
                ClickEvent(ClickKind.LEFT, (draw_rect.x + 10, draw_rect.y + 10), 0.0)
            )
            target = ui.menu.layout()["pen_red"]
            log.append("opened submenu: Draw")
        pointer = PointerSample(
            time.monotonic(), True, None, (target.x + 100, target.y + 30), 1.0
        )
        cv2.imwrite(str(args.snapshot), renderer.compose(scene, pointer))
        print(f"saved {args.snapshot}")
        return

    while True:
        xy = renderer.mouse_position or (BOARD.width / 2, BOARD.height / 2)
        pointer = PointerSample(time.monotonic(), True, None, xy, 1.0)
        renderer.show(renderer.compose(scene, pointer))
        key = renderer.poll(15)
        if key in (ord("q"), 27):
            break
        if key in (ord("n"), ord("p")):
            kind = ClickKind.LEFT if key == ord("n") else ClickKind.RIGHT
            actions = ui.handle_click(ClickEvent(kind, xy, time.monotonic()))
            log.append(
                f"{kind.value} click at ({xy[0]:.0f}, {xy[1]:.0f}) -> {actions or 'no action'}"
            )
    renderer.close()


if __name__ == "__main__":
    main()
