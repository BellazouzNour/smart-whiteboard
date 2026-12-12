"""Runnable demo of the whole interface (07 rendering, 08 ui, 09 content). No hardware needed.

Usage (from the repository root):
    python demo/ui_demo.py                 # window: the mouse is the pointer
    python demo/ui_demo.py --log           # also print the actions in the terminal
    python demo/ui_demo.py --fullscreen --size 1920x1080   # sharp full screen: use your screen size
    python demo/ui_demo.py --tour out_dir  # save a picture of each screen, no window

Keys in the window (dev mode): n = left click (Next), p = right click (Previous), q or ESC = quit.
Draw window (like Paint): choose a tool above the canvas. Pen: a left click starts / stops drawing. Shape (rectangle,
ellipse, triangle, line, arrow): a left click sets the first corner, the pointer shows the shape, the next left click
validates it (right click cancels). Text: a left click places a text box, type with the keyboard, Enter validates.
A right click on a shape or a text picks it, it follows the pointer, and the next click drops it (drag and drop with
two buttons). Fill makes closed shapes solid, Delete removes the selected one, Undo the last one. Image window: a left click on the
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
from whiteboard.common.types import BoardSpec, ClickEvent, ClickKind, PointerSample, Rect
from whiteboard.content import (
    DEFAULT_LESSON_DIRS,
    USER_LESSONS_DIR,
    DraggableObject,
    ImageViewer,
    LessonRenderer,
    LessonStyle,
    ObjectLayer,
    draw_shape,
    choose_import_dialog,
    import_any,
    load_lesson,
    resize,
    scan_lessons,
)
from whiteboard.rendering import Renderer, Scene
from whiteboard.ui import COLORS, STROKES, DocumentCard, UIManager
from whiteboard.ui.screens import content_area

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
        area = content_area("lesson", self.ui.ctx)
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
        self.objects = ObjectLayer([], bounds=content_area("draw", self.ui.ctx))  # shapes and texts of the Draw window
        self.anchor: tuple[int, int] | None = None  # first corner of the shape being drawn
        self.created: list[DraggableObject] = []  # shapes and texts in creation order, for Undo
        self.history: list[str] = []  # "stroke" or "object", in creation order, for Undo
        self._pointer: tuple[float, float] | None = None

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

    def import_lesson(self, source: Path | None = None) -> None:
        """Import a PDF or a folder of images (given, e.g. dropped on the window, or asked
        with the picker), add it to the lessons folder and show it in the library."""
        if source is None:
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
            self._clear_drawing()
        elif action == "draw:undo":
            self._undo()
        elif action == "draw:delete":
            self._finish_text()
            if self.objects.delete_selected():
                self.created = [o for o in self.created if o in self.objects.objects]
                self.history = self._history_without_deleted()
        elif head == "tool":  # another tool (or Fill): whatever was in progress stops
            self.anchor = None
            self._finish_text()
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
            self._clear_drawing()
            self.lesson.restart()
            self.drawing = False
        if action in ("menu:home", "app:reset"):
            self.drawing = False
            self.anchor = None
            self._finish_text()
            self.objects.drop()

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
        if self.ui.screen == "draw":
            self._draw_click(kind, xy)
        elif self.ui.screen == "images" and self.image_viewer is not None:
            (
                self.image_viewer.zoom_in
                if kind is ClickKind.LEFT
                else self.image_viewer.zoom_out
            )(local)
        elif self.ui.screen == "lesson":
            self._run("lesson:next" if kind is ClickKind.LEFT else "lesson:previous")

    # ---------------------------------------------------------------- the Draw window (like Paint)
    def _draw_click(self, kind: ClickKind, xy: tuple[float, float]) -> None:
        """A click on the canvas. Right: cancel the shape in progress, else pick / drop an object. Left: the tool."""
        self._finish_text()
        if self.objects.holding:  # any click drops the object in the hand
            self.objects.click(xy)
            return
        if kind is ClickKind.RIGHT:
            if self.anchor is not None:
                self.anchor = None  # cancel the shape in progress
            elif self.objects.click(xy):  # pick an object
                self.drawing = False
            return
        tool = str(self.ui.selected["tool"])
        point = (round(xy[0]), round(xy[1]))
        if tool == "pen":
            self.drawing = not self.drawing  # click to start drawing, click again to stop
            if self.drawing:
                self.strokes.append((self._pen_color(), self._pen_thickness(), []))
                self.history.append("stroke")
        elif tool == "text":
            obj = DraggableObject(
                self.objects.new_id("text"),
                Rect(point[0], point[1], 70, 40),
                color=self._text_color(),
                kind="text",
                width=self._pen_thickness(),
            )
            self.objects.add(obj)
            self.objects.editing = obj
            self._created(obj)
        elif self.anchor is None:
            self.anchor = point  # first corner
        else:
            self._create_shape(tool, self.anchor, point)
            self.anchor = None

    def _shape_geometry(self, a: tuple[int, int], b: tuple[int, int]) -> tuple[Rect, tuple[int, int]]:
        rect = Rect(min(a[0], b[0]), min(a[1], b[1]), max(1, abs(a[0] - b[0])), max(1, abs(a[1] - b[1])))
        return rect, (0 if a[0] <= b[0] else 1, 0 if a[1] <= b[1] else 1)

    def _create_shape(self, tool: str, a: tuple[int, int], b: tuple[int, int]) -> None:
        if max(abs(a[0] - b[0]), abs(a[1] - b[1])) < 8:
            return  # two clicks at the same place: nothing to draw
        rect, line_from = self._shape_geometry(a, b)
        obj = DraggableObject(
            self.objects.new_id(tool),
            rect,
            color=self._pen_color(),
            kind=tool,
            filled=bool(self.ui.selected["fill"]),
            width=self._pen_thickness(),
            line_from=line_from,
        )
        self.objects.add(obj)
        self._created(obj)

    def _created(self, obj: DraggableObject) -> None:
        self.created.append(obj)
        self.history.append("object")

    def _history_without_deleted(self) -> list[str]:
        """Keep the order of the strokes and the objects that still exist."""
        objects_left = len(self.created)
        kept, seen_objects = [], 0
        for kind in self.history:
            if kind == "object":
                seen_objects += 1
                if seen_objects > objects_left:
                    continue
            kept.append(kind)
        return kept

    def _undo(self) -> None:
        self._finish_text()
        self.anchor = None
        if not self.history:
            return
        if self.history.pop() == "stroke":
            if self.strokes:
                self.strokes.pop()
        elif self.created:
            self.objects.remove(self.created.pop())

    def _clear_drawing(self) -> None:
        self.strokes.clear()
        self.objects.clear()
        self.created.clear()
        self.history.clear()
        self.anchor = None
        self.drawing = False

    # ---------------------------------------------------------------- typing in a text box
    def _finish_text(self) -> None:
        """Stop typing; a text box that stayed empty is removed."""
        obj = self.objects.editing
        self.objects.editing = None
        if obj is not None and not obj.text.strip():
            self.objects.remove(obj)
            if obj in self.created:
                self.created.remove(obj)
                self.history = self._history_without_deleted()

    def handle_key(self, key: int) -> bool:
        """Keys typed while a text box is being edited. True if the key was used (so it is not a shortcut)."""
        obj = self.objects.editing
        if obj is None or key < 0:
            return False
        if key in (13, 10, 27):  # Enter or Escape: done
            self._finish_text()
        elif key in (8, 127):  # Backspace
            obj.set_text(obj.text[:-1])
        elif key >= 32:
            obj.set_text(obj.text + chr(key))
        return True

    @property
    def editing_text(self) -> bool:
        return self.objects.editing is not None

    def _text_color(self) -> tuple[int, int, int]:
        color = self._pen_color()
        return (60, 40, 30) if color == (255, 255, 255) else color  # white text would be invisible on the canvas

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
        self._pointer = xy
        if xy:
            self.objects.follow(xy)  # the picked object follows the pointer
        layer = self._content_layer()
        ui.set_lesson_page(self.lesson.index, self.lesson.count)
        if self.page_viewer is not None and ui.screen == "lesson":
            ui.set_zoom(self.page_viewer.zoom)
        elif self.image_viewer is not None and ui.screen == "images":
            ui.set_zoom(self.image_viewer.zoom)
        scene = Scene(
            layers=[layer] if layer is not None else [],
            overlays=[lambda f: ui.draw(f, pointer), self._draw_objects, self._draw_ink],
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

    def _draw_objects(self, frame: np.ndarray) -> None:
        if self.ui.screen != "draw":
            return
        self.objects.render(frame)
        tool = str(self.ui.selected["tool"])
        if self.anchor is not None and self._pointer is not None and tool not in ("pen", "text"):
            area = self.ui.content_area  # preview of the shape between the first corner and the pointer
            b = (
                min(max(round(self._pointer[0]), area.x), area.x + area.w),
                min(max(round(self._pointer[1]), area.y), area.y + area.h),
            )
            rect, line_from = self._shape_geometry(self.anchor, b)
            draw_shape(frame, tool, rect, self._pen_color(), self._pen_thickness(), bool(self.ui.selected["fill"]), line_from)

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
    xy = (BOARD.width / 2, BOARD.height / 2)
    while True:
        renderer.show(app.frame(xy))
        key = renderer.poll(15)  # the pointer position is read right after the wait, so it is never old
        xy = renderer.mouse_position or xy
        for dropped in renderer.take_dropped_files():  # drag and drop onto the window
            app.import_lesson(dropped)
        if app.handle_key(key):  # typing in a text box: the key is not a shortcut
            continue
        if key in (ord("q"), 27):
            break
        if key in (ord("n"), ord("p")):
            app.click(ClickKind.LEFT if key == ord("n") else ClickKind.RIGHT, xy)
    renderer.close()


if __name__ == "__main__":
    main()
