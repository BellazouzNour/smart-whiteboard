"""Runnable demo of the rendering subsystem (07). No camera or projector needed.

Usage (from the repository root):
    python demo/rendering_demo.py                    # window, the mouse is the pointer
    python demo/rendering_demo.py --fullscreen       # same, fullscreen
    python demo/rendering_demo.py --snapshot out.png # save one frame, no window (headless)

Keys in the window: q or ESC quit, d toggle debug overlay, l toggle "pointer lost" look.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from whiteboard.common.types import BoardSpec, PointerSample
from whiteboard.rendering import (
    RenderConfig,
    Renderer,
    Scene,
    blit,
    draw_rect_outline,
    draw_text,
    fill_rect,
)

BOARD = BoardSpec()


def gradient_layer(board: BoardSpec) -> np.ndarray:
    """A vertical blue gradient, to check that layers fill the board."""
    column = np.linspace(40, 90, board.height).astype(np.uint8)  # (H,)
    layer = np.zeros((board.height, board.width, 3), dtype=np.uint8)
    layer[:, :, 0] = column[:, None]  # blue channel only
    return layer


def menu_overlay(frame: np.ndarray) -> None:
    """A fake main menu (the real one comes from subsystem 08)."""
    draw_text(frame, "Main menu", (640, 70), 1.6, (255, 255, 255), 3, "center")
    for i, label in enumerate(["Draw", "Images", "Lesson"]):
        x, y, w, h = 440, 150 + i * 110, 400, 80
        fill_rect(frame, x, y, w, h, (60, 60, 60), alpha=0.8)  # translucent button
        draw_rect_outline(frame, x, y, w, h, (200, 200, 200), 2)
        draw_text(
            frame, label, (x + w // 2, y + h // 2), 1.2, (255, 255, 255), 2, "center"
        )
    # Small image pasted half outside the frame: checks clipping.
    marker = np.full((120, 120, 3), (0, 140, 255), dtype=np.uint8)
    blit(frame, marker, BOARD.width - 60, 20, alpha=0.9)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument(
        "--snapshot", type=Path, help="save one frame to this PNG and exit"
    )
    args = parser.parse_args()

    config = RenderConfig(fullscreen=args.fullscreen)
    scene = Scene(layers=[gradient_layer(BOARD)], overlays=[menu_overlay])

    if args.snapshot is not None:
        import cv2

        renderer = Renderer(BOARD, replace(config, show_debug=True))
        pointer = PointerSample(time.monotonic(), True, None, (520.0, 190.0), 1.0)
        cv2.imwrite(str(args.snapshot), renderer.compose(scene, pointer))
        print(f"saved {args.snapshot}")
        return

    renderer = Renderer(BOARD, config)
    lost = False
    while True:
        xy = renderer.mouse_position or (BOARD.width / 2, BOARD.height / 2)
        pointer = PointerSample(time.monotonic(), not lost, xy, xy, 1.0)
        renderer.show(renderer.compose(scene, pointer))
        key = renderer.poll(15)
        if key in (ord("q"), 27):
            break
        if key == ord("d"):
            renderer.config = replace(
                renderer.config, show_debug=not renderer.config.show_debug
            )
        if key == ord("l"):
            lost = not lost
    renderer.close()


if __name__ == "__main__":
    main()
