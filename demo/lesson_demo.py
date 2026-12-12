"""Runnable demo of the lesson (subsystem 09): the Pythagoras lesson, page by page.

Usage (from the repository root):
    python demo/lesson_demo.py                          # window, the mouse is the pointer
    python demo/lesson_demo.py --lesson path/to.json    # another lesson file
    python demo/lesson_demo.py --contact-sheet out.png  # one picture with every page, no window

Keys in the window (like the presentation remote: Next = left click, Previous = right click):
    n = next page            p = previous page
    + or i = zoom in (image pages)     - or o = zoom out     a d w s = move     r = reset zoom
    q or ESC = quit
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from whiteboard.common.types import BoardSpec, PointerSample
from whiteboard.content import Lesson, LessonRenderer
from whiteboard.rendering import Renderer, Scene

BOARD = BoardSpec()
DEFAULT_LESSON = (
    Path(__file__).resolve().parents[1] / "assets" / "lessons" / "pythagore.json"
)
PAN_STEP = 60  # board pixels moved by one key press


def contact_sheet(lesson: Lesson, renderer: LessonRenderer, columns: int = 3):
    """One image with all the pages, in a grid (for a quick review of the whole lesson)."""
    import cv2
    import numpy as np

    thumbs = []
    for _ in range(lesson.count):
        thumbs.append(
            cv2.resize(
                renderer.render(lesson), (640, 360), interpolation=cv2.INTER_AREA
            )
        )
        lesson.next()
    lesson.restart()
    while len(thumbs) % columns:
        thumbs.append(np.zeros_like(thumbs[0]))
    rows = [np.hstack(thumbs[i : i + columns]) for i in range(0, len(thumbs), columns)]
    return np.vstack(rows)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--lesson", type=Path, default=DEFAULT_LESSON)
    parser.add_argument(
        "--contact-sheet", type=Path, help="save a picture of all pages and exit"
    )
    args = parser.parse_args()

    lesson = Lesson.from_file(args.lesson)
    lesson_renderer = LessonRenderer(BOARD)

    if args.contact_sheet is not None:
        import cv2

        cv2.imwrite(str(args.contact_sheet), contact_sheet(lesson, lesson_renderer))
        print(f"saved {args.contact_sheet} ({lesson.count} pages)")
        return

    renderer = Renderer(BOARD)
    while True:
        xy = renderer.mouse_position or (BOARD.width / 2, BOARD.height / 2)
        pointer = PointerSample(time.monotonic(), True, None, xy, 1.0)
        scene = Scene(layers=[lesson_renderer.render(lesson)])
        renderer.show(renderer.compose(scene, pointer))
        key = renderer.poll(15)
        viewer = lesson_renderer.viewer
        on_image = lesson.current.kind == "image"
        if key in (ord("q"), 27):
            break
        if key == ord("n"):
            lesson.next()
        elif key == ord("p"):
            lesson.previous()
        elif on_image and key in (ord("+"), ord("="), ord("i")):
            viewer.zoom_in(xy)
        elif on_image and key in (ord("-"), ord("o")):
            viewer.zoom_out(xy)
        elif on_image and key == ord("r"):
            viewer.reset_view()
        elif on_image and key in (ord("a"), ord("d"), ord("w"), ord("s")):
            dx = {ord("a"): PAN_STEP, ord("d"): -PAN_STEP}.get(key, 0)
            dy = {ord("w"): PAN_STEP, ord("s"): -PAN_STEP}.get(key, 0)
            viewer.pan(dx, dy)
    renderer.close()


if __name__ == "__main__":
    main()
