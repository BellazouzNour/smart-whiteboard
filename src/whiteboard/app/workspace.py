"""The content of the windows: canvas, images, lesson pages (subsystem 10).

``ui`` draws the chrome (buttons, bars) and returns *actions*; the content itself belongs to
``drawing`` (06) and ``content`` (09). ``Workspace`` is the glue between them: it runs the content
actions and produces the content layer of the current window. It knows nothing about the pointer
source or the keyboard, which keeps it testable without a window.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from whiteboard.common.drawing import blit
from whiteboard.common.types import BoardSpec, ClickEvent, ClickKind, PointerSample
from whiteboard.content import (
    DEFAULT_LESSON_DIRS,
    USER_LESSONS_DIR,
    ImageViewer,
    Lesson,
    LessonInfo,
    LessonPage,
    LessonRenderer,
    LessonStyle,
    ViewerConfig,
    choose_import_dialog,
    import_any,
    load_lesson,
    resize,
    scan_lessons,
)
from whiteboard.content.library import IMAGE_EXTENSIONS
from whiteboard.drawing import Canvas, Pen
from whiteboard.ui import COLORS, STROKES, DocumentCard, UIManager

log = logging.getLogger(__name__)

ASSETS_DIR = Path(__file__).resolve().parents[3] / "assets"
MAX_IMAGES = 5  # the strip of the Images window holds five thumbnails
BACKGROUND = (
    24,
    16,
    10,
)  # BGR, behind images and lesson pages (same as the UI wallpaper tone)
DEFAULT_ZOOM_STEP = 1.5
ZOOM_STEPS = {"slow": 1.25, "normal": 1.5, "fast": 2.0}  # action setting:zoom:<name>
# The lesson page is drawn at the size of the board, then cropped to the window area. These two
# values keep the page text clear of the title bar and the toolbar of the Lesson window (see ui).
LESSON_STYLE = LessonStyle(show_chrome=False, footer_h=100, body_top=150)
# Image pages (imported PDFs, folders of images) are drawn at the size of the content area, with no
# margins, so nothing is cropped.
IMAGE_PAGE_STYLE = LessonStyle(show_chrome=False, footer_h=0, body_top=0)
_EMPTY_LESSON_PAGE = LessonPage("No lesson", "text", "Add a lesson in assets/lessons.")


class Workspace:
    """Runs the content actions of ``ui`` and builds the content of the current window."""

    def __init__(
        self,
        board: BoardSpec,
        ui: UIManager,
        assets_dir: Path = ASSETS_DIR,
        lesson_dirs: list[Path] | None = None,
        import_dir: Path = USER_LESSONS_DIR,
        chooser: Callable[[], Path | None] = choose_import_dialog,
    ) -> None:
        self.board = board
        self.ui = ui
        self.assets_dir = assets_dir
        self.import_dir = import_dir
        self.chooser = (
            chooser  # the system folder picker (replaced by a fake one in tests)
        )
        self.lesson_dirs = (
            list(lesson_dirs) if lesson_dirs is not None else list(DEFAULT_LESSON_DIRS)
        )
        self.zoom_step = DEFAULT_ZOOM_STEP

        # Drawing (06): created when the Draw window is first opened, because its size is the
        # size of the content area of that window.
        self.canvas: Canvas | None = None

        # Images (09): the pictures of assets/images, one viewer per picture (zoom is remembered).
        self.images = self._load_images(assets_dir / "images")
        self._image_viewers: dict[int, ImageViewer] = {}
        width, height = ui.thumbnail_size
        ui.set_thumbnails([resize(image, (width, height)) for image in self.images])

        # Lessons (09)
        self.library: list[LessonInfo] = []
        self.lesson = Lesson([_EMPTY_LESSON_PAGE], title="No lesson")
        self.lesson_renderer = LessonRenderer(
            board, assets_dir=assets_dir, style=LESSON_STYLE
        )
        self._image_page_renderer: LessonRenderer | None = None  # built when an image page is shown
        self._page_viewer: ImageViewer | None = None
        self._page_key: int | None = None  # index of the page the viewer shows
        self.refresh_library()
        if self.library:
            self.open_lesson(0)

    # ------------------------------------------------------------------ loading
    @staticmethod
    def _load_images(folder: Path) -> list[NDArray[np.uint8]]:
        """The first pictures of the folder (sorted by name); unreadable files are skipped."""
        if not folder.is_dir():
            return []
        images: list[NDArray[np.uint8]] = []
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() not in IMAGE_EXTENSIONS:
                continue
            image = cv2.imread(str(path))
            if image is None:
                log.warning("cannot read image %s", path)
                continue
            images.append(image)
        return images[:MAX_IMAGES]

    def refresh_library(self) -> None:
        """Read the lessons folders again and show them as cards in the Documents window."""
        self.library = scan_lessons(self.lesson_dirs)
        cards = [
            DocumentCard(
                info.title, f"{info.pages} page" + ("s" if info.pages != 1 else "")
            )
            for info in self.library
        ]
        self.ui.set_documents(cards)

    def open_lesson(self, index: int) -> None:
        """Show lesson ``index`` of the library. A broken file is reported, never fatal."""
        try:
            self.lesson = load_lesson(self.library[index])
        except (ValueError, OSError, IndexError) as error:
            log.warning("cannot open lesson %s: %s", index, error)
            return
        self._page_viewer, self._page_key = (
            None,
            None,
        )  # the viewer must show the new first page
        self.ui.set_window_title(self.lesson.title, screen="lesson")

    def import_lesson(self) -> None:
        """Ask for a PDF or a folder of images, add it to the lessons folder, show it in the library."""
        source = self.chooser()
        if source is None:
            return
        try:
            info = import_any(source, self.import_dir)
        except (ValueError, OSError, RuntimeError) as error:  # RuntimeError: PyMuPDF missing
            log.warning("cannot import %s: %s", source, error)
            return
        self.refresh_library()
        index = next(
            (i for i, item in enumerate(self.library) if item.path == info.path), None
        )
        if index is not None:
            self.ui.select("document", index)

    # ------------------------------------------------------------------ actions
    def apply(self, action: str) -> bool:
        """Run one content action of ``ui``. True if the action was understood (even if it did nothing)."""
        if action.startswith("pen:"):
            return True  # the interface already remembers the color and the thickness
        if action == "draw:clear":
            if self.canvas is not None:
                self.canvas.clear()
        elif action == "draw:undo":
            if self.canvas is not None:
                self.canvas.undo()
        elif action.startswith("lesson:open:"):
            self.open_lesson(int(action.rsplit(":", 1)[1]))
        elif action == "lesson:next":
            self.lesson.next()
        elif action == "lesson:previous":
            self.lesson.previous()
        elif action == "documents:import":
            self.import_lesson()
        elif action in ("zoom:in", "zoom:out", "zoom:reset"):
            self._zoom(action.split(":")[1])
        elif action.startswith("image:select:"):
            self.ui.select("image", int(action.rsplit(":", 1)[1]))
        elif action.startswith("setting:zoom:"):
            self._set_zoom_step(ZOOM_STEPS[action.rsplit(":", 1)[1]])
        elif action == "menu:home":
            self.stop_drawing()
        elif action == "app:reset":
            self.reset()
        elif action.startswith("goto:"):
            self.stop_drawing()  # ui already changed the screen
        else:
            return False
        return True

    def reset(self) -> None:
        """Back to the initial state: no drawing, first page, original zoom everywhere."""
        if self.canvas is not None:
            self.canvas.clear()
        self.lesson.restart()
        self._image_viewers.clear()
        self._page_viewer, self._page_key = None, None
        self._set_zoom_step(DEFAULT_ZOOM_STEP)

    def stop_drawing(self) -> None:
        if self.canvas is not None:
            self.canvas.end_stroke()

    def _set_zoom_step(self, step: float) -> None:
        self.zoom_step = step
        viewers = list(self._image_viewers.values()) + (
            [self._page_viewer] if self._page_viewer else []
        )
        for viewer in viewers:
            viewer.config = replace(viewer.config, zoom_step=step)

    # ------------------------------------------------------------------ viewers
    def _image_viewer(self) -> ImageViewer | None:
        """Viewer of the picture selected in the Images window (None if there is no picture)."""
        if not self.images or self.ui.screen != "images":
            return None
        index = min(max(int(str(self.ui.selected["image"])), 0), len(self.images) - 1)
        viewer = self._image_viewers.get(index)
        if viewer is None:
            area = self.ui.content_area
            viewer = ImageViewer(
                BoardSpec(area.w, area.h), ViewerConfig(zoom_step=self.zoom_step)
            )
            viewer.set_image(self.images[index])
            self._image_viewers[index] = viewer
        return viewer

    def _lesson_viewer(self) -> ImageViewer | None:
        """Viewer of the current lesson page (rebuilt when the page changes)."""
        if self.ui.screen != "lesson":
            return None
        if self._page_viewer is None or self._page_key != self.lesson.index:
            area = self.ui.content_area
            if self.lesson.current.kind == "image":
                page = self._image_renderer(area.w, area.h).render(self.lesson)
            else:
                page = self.lesson_renderer.render(self.lesson)[
                    area.y : area.y + area.h, area.x : area.x + area.w
                ]
            self._page_viewer = ImageViewer(
                BoardSpec(area.w, area.h), ViewerConfig(zoom_step=self.zoom_step)
            )
            self._page_viewer.set_image(page.copy())
            self._page_key = self.lesson.index
        return self._page_viewer


    def _image_renderer(self, width: int, height: int) -> LessonRenderer:
        """Renderer for image pages, at the size of the content area (rebuilt if that size changes)."""
        renderer = self._image_page_renderer
        if renderer is None or (renderer.board.width, renderer.board.height) != (width, height):
            renderer = LessonRenderer(
                BoardSpec(width, height), assets_dir=self.assets_dir, style=IMAGE_PAGE_STYLE
            )
            self._image_page_renderer = renderer
        return renderer


    def _zoom_viewer(self) -> ImageViewer | None:
        return (
            self._image_viewer()
            if self.ui.screen == "images"
            else self._lesson_viewer()
        )

    def _zoom(self, what: str) -> None:
        viewer = self._zoom_viewer()
        if viewer is None:
            return
        {"in": viewer.zoom_in, "out": viewer.zoom_out, "reset": viewer.reset_view}[
            what
        ]()

    # ------------------------------------------------------------------ clicks on the content
    def content_click(self, click: ClickEvent) -> None:
        """A click that is not on a button: the content of the window decides what it means."""
        screen = self.ui.screen
        if screen not in ("draw", "images", "lesson"):
            return
        area = self.ui.content_area
        if not area.contains(click.board_xy):
            return
        local = (click.board_xy[0] - area.x, click.board_xy[1] - area.y)
        left = click.kind is ClickKind.LEFT
        if screen == "draw":
            if left:
                self._toggle_stroke(local)
            elif self.canvas is not None:
                self.canvas.undo()  # right click = erase the last stroke
        elif screen == "images":
            viewer = self._image_viewer()
            if viewer is not None:
                (viewer.zoom_in if left else viewer.zoom_out)(local)
        else:  # lesson: left = next page, right = previous page
            self.apply("lesson:next" if left else "lesson:previous")

    def _current_pen(self) -> Pen:
        selected = self.ui.selected
        return Pen(
            dict(COLORS)[str(selected["color"])], dict(STROKES)[str(selected["stroke"])]
        )

    def _toggle_stroke(self, local: tuple[float, float]) -> None:
        """Click to put the pen down, click again to lift it (the remote has only two buttons)."""
        if self.canvas is None:
            area = self.ui.content_area
            self.canvas = Canvas(area.w, area.h)
        if self.canvas.is_drawing:
            self.canvas.end_stroke()
        else:
            self.canvas.begin_stroke(self._current_pen(), local)

    # ------------------------------------------------------------------ every frame
    def update(self, pointer: PointerSample) -> None:
        """Extend the stroke in progress with the pointer; lift the pen if it left the canvas."""
        canvas = self.canvas
        if canvas is None or not canvas.is_drawing:
            return
        xy = pointer.board_xy
        if (
            self.ui.screen != "draw"
            or xy is None
            or not self.ui.content_area.contains(xy)
        ):
            canvas.end_stroke()
            return
        if (
            pointer.visible
        ):  # while the pointer is lost, keep the stroke open but do not move
            area = self.ui.content_area
            canvas.add_point((xy[0] - area.x, xy[1] - area.y))

    def prepare_frame(self) -> NDArray[np.uint8] | None:
        """Tell ``ui`` the page number and the zoom, and return the content layer (None if no layer).

        The layer is a board-sized image: images and lesson pages are placed in the content area.
        """
        ui = self.ui
        ui.set_lesson_page(self.lesson.index, self.lesson.count)
        viewer = (
            self._image_viewer() if ui.screen == "images" else self._lesson_viewer()
        )
        if viewer is None:
            ui.set_zoom(None)
            return None
        ui.set_zoom(viewer.zoom)
        area = ui.content_area
        layer = np.empty((self.board.height, self.board.width, 3), dtype=np.uint8)
        layer[:] = BACKGROUND
        blit(layer, viewer.render(), area.x, area.y)
        return layer

    def draw_ink(self, frame: NDArray[np.uint8]) -> None:
        """Overlay the strokes of the Draw window, clipped to the canvas (the canvas is black = empty)."""
        if self.ui.screen != "draw" or self.canvas is None:
            return
        area = self.ui.content_area
        ink = self.canvas.render()
        region = frame[area.y : area.y + area.h, area.x : area.x + area.w]
        if region.shape != ink.shape:
            return
        covered = ink.any(axis=2)
        region[covered] = ink[covered]