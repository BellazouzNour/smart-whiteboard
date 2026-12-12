"""Runnable demo of the whole interface (07 rendering, 08 ui, 09 content). No hardware needed.

Usage (from the repository root):
    python demo/ui_demo.py                 # window: the mouse is the pointer
    python demo/ui_demo.py --log           # also print the actions in the terminal
    python demo/ui_demo.py --fullscreen --size 1920x1080   # sharp full screen: use your screen size
    python demo/ui_demo.py --tour out_dir  # save a picture of each screen, no window

Keys in the window (dev mode): n = left click (Next), p = right click (Previous), q or ESC = quit.
Draw window: a left click on the canvas starts / stops drawing. Image window: a left click on the
picture zooms in at the pointer, a right click zooms out. Lesson window: a left click on the page
goes to the next page, a right click to the previous one.

This file plays the role of ``app`` (subsystem 10) in a very simple way: it reads the actions that
``ui`` returns and runs them. It is a model, not the real application.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import cv2
import numpy as np

from whiteboard.common.drawing import blit
from whiteboard.common.types import BoardSpec, ClickEvent, ClickKind, PointerSample
from whiteboard.content import (
    DEFAULT_LESSON_DIRS,
    USER_LESSONS_DIR,
    ImageViewer,
    LessonRenderer,
    LessonStyle,
    choose_import_dialog,
    import_any,
    load_lesson,
    resize,
    scan_lessons,
)
from whiteboard.rendering import Renderer, Scene
from whiteboard.ui import COLORS, STROKES, DocumentCard, UIManager

BOARD = BoardSpec()
ASSETS = Path(__file__).resolve().parents[1] / "assets"
IMAGES = ["pythagore_triangle.png", "pythagore_carres.png", "sample_diagram.png"]
POINTER_RADIUS = {"small": 6, "medium": 10, "large": 16}
ZOOM_STEP = {"slow": 1.25, "normal": 1.5, "fast": 2.0}
BACKGROUND = (250, 248, 245)  # light, like the interface


class DemoApp:
    """Connects the interface to the content: reads the actions of ``ui`` and runs them."""

    def __init__(
        self,
        log: bool = False,
        lesson_dirs: list[Path] | None = None,
        import_dir: Path = USER_LESSONS_DIR,
        chooser=choose_import_dialog,
    ) -> None:
        self.log = log
        self.import_dir = import_dir
        self.lesson_dirs = (
            lesson_dirs if lesson_dirs is not None else list(DEFAULT_LESSON_DIRS)
        )
        self.chooser = (
            chooser  # the system PDF / folder picker (replaced by a fake one in tests)
        )
        self.renderer = Renderer(BOARD)
        self.ui = UIManager(BOARD)
        self.library: list = []
        self.refresh_library()
        self.lesson = load_lesson(
            self.library[0]
        )  # the first lesson of the library is shown first
        self.ui.set_window_title(self.lesson.title, screen="lesson")
        style = LessonStyle(show_chrome=False, footer_h=100, body_top=150)
        self.lesson_renderer = LessonRenderer(BOARD, assets_dir=ASSETS, style=style)
        # image pages (imported PDFs): drawn at the size of the content area, so nothing is cropped
        area = self.ui.content_area
        self.image_page_renderer = LessonRenderer(
            BoardSpec(area.w, area.h),
            assets_dir=ASSETS,
            style=LessonStyle(show_chrome=False, footer_h=0, body_top=0),
        )
        self.images = [cv2.imread(str(ASSETS / "images" / name)) for name in IMAGES]
        w, h = self.ui.thumbnail_size
        self.ui.set_thumbnails([resize(img, (w, h)) for img in self.images])
        self.image_viewer: ImageViewer | None = None
        self.page_viewer: ImageViewer | None = None
        self._page_key: int | None = None
        self._image_key: int | None = None
        self.strokes: list[tuple[tuple[int, int, int], int, list[tuple[int, int]]]] = []
        self.drawing = False

    def refresh_library(self) -> None:
        """Read the lessons folders again and show them as cards in the Documents window."""
        self.library = scan_lessons(self.lesson_dirs)
        cards = [
            DocumentCard(i.title, f"{i.pages} page" + ("s" if i.pages != 1 else ""))
            for i in self.library
        ]
        self.ui.set_documents(cards)

    def open_lesson(self, index: int) -> None:
        try:
            self.lesson = load_lesson(self.library[index])
        except (
            ValueError,
            OSError,
        ) as error:  # a file that disappeared or became invalid
            print(f"cannot open this lesson: {error}")
            return
        self._page_key = None  # the page viewer must show the new first page
        self.page_viewer = None
        self.ui.set_window_title(self.lesson.title, screen="lesson")

    def import_lesson(self) -> None:
        """Ask for a PDF or a folder of images, add it to the lessons folder and show it in the library."""
        source = self.chooser()
        if source is None:
            return
        try:
            info = import_any(source, self.import_dir)
        except (ValueError, OSError, RuntimeError) as error:
            print(f"cannot import this document: {error}")
            return
        self.refresh_library()
        index = next(
            (i for i, lesson in enumerate(self.library) if lesson.path == info.path),
            None,
        )
        if index is not None:
            self.ui.select("document", index)

    # ---------------------------------------------------------------- running the actions
    def click(self, kind: ClickKind, xy: tuple[float, float]) -> None:
        actions = self.ui.handle_click(ClickEvent(kind, xy, time.monotonic()))
        for action in actions:
            if self.log:
                print(action)
            self._run(action)
        if not actions:
            self._content_click(kind, xy)

    def _run(self, action: str) -> None:
        head, _, tail = action.partition(":")
        if head == "pen" and tail in dict(COLORS):
            pass  # the interface already remembers the color
        elif action == "draw:clear":
            self.strokes.clear()
        elif action == "draw:undo" and self.strokes:
            self.strokes.pop()
        elif action.startswith("lesson:open:"):
            self.open_lesson(int(action.rsplit(":", 1)[1]))
        elif action == "documents:import":
            self.import_lesson()
        elif action == "lesson:next":
            self.lesson.next()
        elif action == "lesson:previous":
            self.lesson.previous()
        elif head == "zoom" and tail in ("in", "out", "reset"):
            viewer = self._zoom_target()
            if viewer is not None:
                {
                    "in": viewer.zoom_in,
                    "out": viewer.zoom_out,
                    "reset": viewer.reset_view,
                }[tail]()
        elif action.startswith("image:select:"):
            self.ui.select("image", int(action.rsplit(":", 1)[1]))
        elif action.startswith("setting:pointer:"):
            size = round(POINTER_RADIUS[action.rsplit(":", 1)[1]] * BOARD.width / 1280)
            self.renderer.config = replace(self.renderer.config, pointer_radius=size)
        elif action.startswith("setting:zoom:"):
            self._zoom_step = ZOOM_STEP[action.rsplit(":", 1)[1]]
        elif action == "app:reset":
            self.strokes.clear()
            self.lesson.restart()
            self.drawing = False
        if action in ("menu:home", "app:reset"):
            self.drawing = False

    _zoom_step = 1.5

    def _zoom_target(self) -> ImageViewer | None:
        viewer = self.image_viewer if self.ui.screen == "images" else self.page_viewer
        if viewer is not None:
            viewer.config = replace(viewer.config, zoom_step=self._zoom_step)
        return viewer

    def _content_click(self, kind: ClickKind, xy: tuple[float, float]) -> None:
        """A click that is not on a button: the content of the window decides."""
        area = self.ui.content_area
        if not area.contains(xy):
            return
        local = (xy[0] - area.x, xy[1] - area.y)
        if self.ui.screen == "draw" and kind is ClickKind.LEFT:
            self.drawing = (
                not self.drawing
            )  # click to start drawing, click again to stop
            if self.drawing:
                self.strokes.append((self._pen_color(), self._pen_thickness(), []))
        elif self.ui.screen == "images" and self.image_viewer is not None:
            (
                self.image_viewer.zoom_in
                if kind is ClickKind.LEFT
                else self.image_viewer.zoom_out
            )(local)
        elif self.ui.screen == "lesson":
            self._run("lesson:next" if kind is ClickKind.LEFT else "lesson:previous")

    def _pen_color(self) -> tuple[int, int, int]:
        return dict(COLORS)[str(self.ui.selected["color"])]

    def _pen_thickness(self) -> int:
        return dict(STROKES)[str(self.ui.selected["stroke"])]

    # ---------------------------------------------------------------- drawing one frame
    def frame(self, xy: tuple[float, float] | None) -> np.ndarray:
        ui = self.ui
        pointer = PointerSample(time.monotonic(), True, None, xy, 1.0) if xy else None
        if self.drawing and xy and self.strokes and ui.content_area.contains(xy):
            self.strokes[-1][2].append((round(xy[0]), round(xy[1])))
        layer = self._content_layer()
        ui.set_lesson_page(self.lesson.index, self.lesson.count)
        if self.page_viewer is not None and ui.screen == "lesson":
            ui.set_zoom(self.page_viewer.zoom)
        elif self.image_viewer is not None and ui.screen == "images":
            ui.set_zoom(self.image_viewer.zoom)
        scene = Scene(
            layers=[layer] if layer is not None else [],
            overlays=[lambda f: ui.draw(f, pointer), self._draw_ink],
        )
        return self.renderer.compose(scene, pointer)

    def _content_layer(self) -> np.ndarray | None:
        ui, area = self.ui, self.ui.content_area
        if ui.screen == "images":
            index = int(str(ui.selected["image"]))
            if self.image_viewer is None or self._image_key != index:
                self.image_viewer = ImageViewer(BoardSpec(area.w, area.h))
                self.image_viewer.set_image(self.images[index])
                self._image_key = index
            viewer = self.image_viewer
        elif ui.screen == "lesson":
            if self.page_viewer is None or self._page_key != self.lesson.index:
                if self.lesson.current.kind == "image":
                    page = self.image_page_renderer.render(self.lesson)
                else:
                    page = self.lesson_renderer.render(self.lesson)[
                        area.y : area.y + area.h, area.x : area.x + area.w
                    ]
                self.page_viewer = ImageViewer(BoardSpec(area.w, area.h))
                self.page_viewer.set_image(page.copy())
                self._page_key = self.lesson.index
            viewer = self.page_viewer
        else:
            return None
        layer = np.empty((BOARD.height, BOARD.width, 3), dtype=np.uint8)
        layer[:] = BACKGROUND
        blit(layer, viewer.render(), area.x, area.y)
        return layer

    def _draw_ink(self, frame: np.ndarray) -> None:
        """The strokes of the Draw window, clipped to the canvas."""
        if self.ui.screen != "draw" or not self.strokes:
            return
        area = self.ui.content_area
        ink = np.zeros((area.h, area.w, 3), dtype=np.uint8)
        mask = np.zeros((area.h, area.w), dtype=np.uint8)
        for color, thickness, points in self.strokes:
            local = [(x - area.x, y - area.y) for x, y in points]
            for p, q in pairwise(local):
                cv2.line(ink, p, q, color, thickness, cv2.LINE_AA)
                cv2.line(mask, p, q, 255, thickness, cv2.LINE_AA)
        region = frame[area.y : area.y + area.h, area.x : area.x + area.w]
        covered = mask > 0
        region[covered] = ink[covered]


def run_tour(folder: Path) -> None:
    """Save a picture of each screen (scripted clicks), for a quick look at the whole interface."""
    folder.mkdir(parents=True, exist_ok=True)
    app = DemoApp()
    ui = app.ui

    def control(cid: str):
        return next(c for c in ui.controls_for(ui.screen) if c.id == cid)

    def center(cid: str) -> tuple[float, float]:
        r = control(cid).rect
        return r.x + r.w / 2, r.y + r.h / 2

    def save(name: str, xy: tuple[float, float] | None) -> None:
        cv2.imwrite(str(folder / f"{name}.png"), app.frame(xy))

    save("1-desktop", center("lesson"))
    app.click(ClickKind.LEFT, center("draw"))
    app.click(ClickKind.LEFT, center("color_red"))
    area = ui.content_area
    app.click(ClickKind.LEFT, (area.x + 200, area.y + 450))  # start drawing a triangle
    for x, y in [
        (200, 450),
        (200, 150),
        (200, 450),
        (200, 150),
        (520, 450),
        (200, 450),
    ]:
        app.frame((area.x + x, area.y + y))
    app.click(ClickKind.LEFT, (area.x + 200, area.y + 450))  # stop
    save("2-draw", (area.x + 700, area.y + 300))
    app.click(ClickKind.LEFT, center("home"))
    app.click(ClickKind.LEFT, center("images"))
    app.click(ClickKind.LEFT, center("thumb_1"))
    app.frame(None)
    ia = ui.content_area
    for _ in range(2):
        app.click(ClickKind.LEFT, (ia.x + 600, ia.y + 250))
    save("3-images", center("zoom_in"))
    app.click(ClickKind.LEFT, center("home"))
    app.click(ClickKind.LEFT, center("lesson"))
    for _ in range(5):
        app.click(ClickKind.LEFT, center("next"))
    save("4-lesson", center("next"))
    app.click(ClickKind.LEFT, center("home"))
    app.click(ClickKind.LEFT, center("settings"))
    app.click(ClickKind.LEFT, center_of_menu(ui, "pointer"))
    save("5-settings", center_of_menu(ui, "pointer_medium"))
    print(f"saved 5 pictures in {folder}")


def center_of_menu(ui: UIManager, item_id: str) -> tuple[float, float]:
    r = ui.menu.layout()[item_id]
    return r.x + r.w / 2, r.y + r.h / 2


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--log", action="store_true", help="print the actions in the terminal"
    )
    parser.add_argument(
        "--tour",
        type=Path,
        help="save a picture of each screen in this folder and exit",
    )
    parser.add_argument(
        "--size",
        default="1280x720",
        help="board size in pixels, WIDTHxHEIGHT. Use the resolution of your screen or projector\n"
        "(for example 1920x1080) so that nothing is stretched and the text stays sharp",
    )
    parser.add_argument("--fullscreen", action="store_true", help="open in full screen")
    args = parser.parse_args()
    global BOARD
    width, height = (int(v) for v in args.size.lower().split("x"))
    BOARD = BoardSpec(width, height)
    if args.tour is not None:
        run_tour(args.tour)
        return
    app = DemoApp(log=args.log)
    renderer = app.renderer
    scale = BOARD.width / 1280  # the pointer grows with the board
    renderer.config = replace(renderer.config, pointer_radius=round(10 * scale))
    if args.fullscreen:
        renderer.set_fullscreen(True)
    while True:
        xy = renderer.mouse_position or (BOARD.width / 2, BOARD.height / 2)
        renderer.show(app.frame(xy))
        key = renderer.poll(15)
        if key in (ord("q"), 27):
            break
        if key in (ord("n"), ord("p")):
            app.click(ClickKind.LEFT if key == ord("n") else ClickKind.RIGHT, xy)
    renderer.close()


if __name__ == "__main__":
    main()
