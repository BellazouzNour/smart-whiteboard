"""Runnable demo of the content subsystem (09): image viewer with zoom and pan.

Usage (from the repository root):
    python demo/content_demo.py                          # window, the mouse is the pointer
    python demo/content_demo.py --image path/to/pic.png  # your own image
    python demo/content_demo.py --snapshot out.png       # save a zoomed frame, no window

Keys in the window:
    + or i = zoom in at the pointer     - or o = zoom out at the pointer
    a d w s = move the view (pan)       r = back to the original view
    m = switch between smooth (bilinear) and blocky (nearest) zoom      q or ESC = quit
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from whiteboard.common.drawing import draw_text, fill_rect
from whiteboard.common.types import BoardSpec, PointerSample
from whiteboard.content import ImageViewer
from whiteboard.rendering import Renderer, Scene

BOARD = BoardSpec()
DEFAULT_IMAGE = (
    Path(__file__).resolve().parents[1] / "assets" / "images" / "sample_diagram.png"
)
PAN_STEP = 60  # board pixels moved by one key press


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--image", type=Path, default=DEFAULT_IMAGE)
    parser.add_argument(
        "--snapshot", type=Path, help="save one zoomed frame to this PNG and exit"
    )
    args = parser.parse_args()

    viewer = ImageViewer(BOARD)
    viewer.load(str(args.image))
    renderer = Renderer(BOARD)

    def info_overlay(frame) -> None:
        fill_rect(frame, 0, 0, 470, 40, (0, 0, 0), alpha=0.6)
        text = f"zoom x{viewer.zoom:.2f}   {viewer.config.method}   (r reset, q quit)"
        draw_text(frame, text, (10, 10), 0.6, (0, 255, 0), 1)

    if args.snapshot is not None:
        import cv2

        for _ in range(
            3
        ):  # zoom in three times around the middle of the lower-right quarter
            viewer.zoom_in((900.0, 520.0))
        pointer = PointerSample(time.monotonic(), True, None, (900.0, 520.0), 1.0)
        frame = renderer.compose(
            Scene(layers=[viewer.render()], overlays=[info_overlay]), pointer
        )
        cv2.imwrite(str(args.snapshot), frame)
        print(f"saved {args.snapshot}")
        return

    while True:
        xy = renderer.mouse_position or (BOARD.width / 2, BOARD.height / 2)
        pointer = PointerSample(time.monotonic(), True, None, xy, 1.0)
        scene = Scene(layers=[viewer.render()], overlays=[info_overlay])
        renderer.show(renderer.compose(scene, pointer))
        key = renderer.poll(15)
        if key in (ord("q"), 27):
            break
        if key in (ord("+"), ord("="), ord("i")):
            viewer.zoom_in(xy)
        elif key in (ord("-"), ord("o")):
            viewer.zoom_out(xy)
        elif key == ord("r"):
            viewer.reset_view()
        elif key in (ord("a"), ord("d"), ord("w"), ord("s")):
            dx = {ord("a"): PAN_STEP, ord("d"): -PAN_STEP}.get(
                key, 0
            )  # content follows the "drag"
            dy = {ord("w"): PAN_STEP, ord("s"): -PAN_STEP}.get(key, 0)
            viewer.pan(dx, dy)
        elif key == ord("m"):
            method = "nearest" if viewer.config.method == "bilinear" else "bilinear"
            viewer.config = replace(viewer.config, method=method)  # type: ignore[misc]
            viewer.reset_view()  # also clears the cache so the new method is used
    renderer.close()


if __name__ == "__main__":
    main()
