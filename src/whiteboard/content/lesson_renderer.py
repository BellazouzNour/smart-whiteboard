"""Draw the current lesson page on the board (subsystem 09).

Three kinds of page: ``text`` (title and formatted text), ``image`` (the image viewer with a
title bar) and ``draw`` (instructions beside an empty drawing area; the drawing itself is
done by the drawing subsystem, 06, on top of this frame).

Text format of a ``text`` page (one paragraph per line):
    ``> formula``   a highlighted formula, centered in a box
    ``- item``      a bullet point
    (empty line)    extra vertical space
    anything else   a normal paragraph, wrapped to the page width
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.drawing import (
    Color,
    draw_disk,
    draw_rounded_rect,
    draw_text,
    fill_rect,
    text_size,
    vertical_gradient,
)
from whiteboard.common.types import BoardSpec, Rect

from .layout import wrap_text
from .lesson import Lesson, LessonPage
from .viewer import ImageViewer, ViewerConfig

DEFAULT_ASSETS = Path(__file__).resolve().parents[3] / "assets"  # <repo>/assets


@dataclass(frozen=True)
class LessonStyle:
    """Sizes and colors (BGR) of the lesson pages."""

    bg_top: Color = (255, 252, 250)
    bg_bottom: Color = (252, 240, 228)
    color_title: Color = (80, 45, 25)
    color_text: Color = (75, 55, 40)
    color_accent: Color = (210, 100, 30)
    color_formula_fill: Color = (253, 244, 235)
    color_hint: Color = (150, 130, 115)
    color_error: Color = (50, 50, 200)
    margin: int = 90
    title_scale: float = 1.7
    body_scale: float = (
        1.2  # starting size; shrinks (down to min_body_scale) if the text is too long
    )
    min_body_scale: float = 0.7
    formula_scale_factor: float = 1.25  # formulas are a bit bigger than the body text
    line_spacing: float = 1.55
    body_top: int = 190
    footer_h: int = 70
    show_hint: bool = False  # footer hint about the remote buttons (the toolbar of the window replaces it)
    show_chrome: bool = True  # title bar of image pages and page number; False inside an application window

    def scaled(self, k: float) -> "LessonStyle":
        """The same style for a board ``k`` times bigger than 1280 x 720 (sizes and text grow with it)."""
        if k == 1.0:
            return self
        return replace(
            self,
            margin=round(self.margin * k),
            title_scale=self.title_scale * k,
            body_scale=self.body_scale * k,
            min_body_scale=self.min_body_scale * k,
            body_top=round(self.body_top * k),
            footer_h=round(self.footer_h * k),
        )


class LessonRenderer:
    """Turn the current page of a ``Lesson`` into a board-sized image."""

    def __init__(
        self,
        board: BoardSpec,
        assets_dir: str | Path | None = None,
        style: LessonStyle | None = None,
        viewer_config: ViewerConfig | None = None,
    ) -> None:
        self.board = board
        self.assets_dir = Path(assets_dir) if assets_dir is not None else DEFAULT_ASSETS
        self.k = board.width / 1280  # everything grows with the board (1.0 for 1280 x 720)
        self.style = (style or LessonStyle()).scaled(self.k)
        self.viewer = ImageViewer(
            board, viewer_config
        )  # `app` may call zoom_in / pan on it
        self._viewer_path: Path | None = None
        self._cache: dict[tuple[LessonPage, int, int], NDArray[np.uint8]] = {}
        self._background = vertical_gradient(
            board.width, board.height, self.style.bg_top, self.style.bg_bottom
        )

    # ------------------------------------------------------------------ public
    @property
    def draw_area(self) -> Rect:
        """The drawing area of a ``draw`` page (right part of the board)."""
        s = self.style
        x = self.board.width * 5 // 12
        return Rect(
            x,
            s.body_top - round(30 * self.k),
            self.board.width - x - s.margin // 2,
            self.board.height - s.body_top - s.footer_h + 10,
        )

    def render(self, lesson: Lesson) -> NDArray[np.uint8]:
        """Return the ``(board.height, board.width, 3)`` image of the current page.

        The result must be treated as read-only (it may be a cached frame).
        """
        page, index, count = lesson.current, lesson.index, lesson.count
        if page.kind == "image":
            return self._render_image(page, index, count, lesson.base_dir)
        key = (page, index, count)
        if key not in self._cache:
            frame = self._background.copy()
            self._draw_title(frame, page.title)
            if page.kind == "text":
                self._draw_body(
                    frame,
                    page.content,
                    self.board.width - 2 * self.style.margin,
                    self.style.margin,
                )
            else:  # "draw"
                self._draw_instructions(frame, page.content)
            self._draw_footer(frame, index, count)
            self._cache[key] = frame
        return self._cache[key]

    # ------------------------------------------------------------------ pieces
    def _draw_title(self, frame: NDArray[np.uint8], title: str) -> None:
        s = self.style
        k = self.k
        draw_text(frame, title, (s.margin, round(70 * k)), s.title_scale, s.color_title, max(3, round(3 * k)))
        draw_rounded_rect(
            frame,
            s.margin,
            round(70 * k) + text_size(title, s.title_scale, 3)[1] + round(22 * k),
            round(120 * k),
            round(6 * k),
            round(3 * k),
            fill=s.color_accent,
        )

    def _draw_footer(
        self, frame: NDArray[np.uint8], index: int, count: int, dark: bool = False
    ) -> None:
        s = self.style
        if (
            not s.show_chrome
        ):  # inside an application window the toolbar shows the page number
            return
        y = self.board.height - round(45 * self.k)
        if dark:
            fill_rect(
                frame,
                0,
                self.board.height - s.footer_h + 10,
                self.board.width,
                s.footer_h - 10,
                (255, 255, 255),
                alpha=0.75,
            )
        label = f"{index + 1} / {count}"
        draw_text(
            frame,
            label,
            (self.board.width - s.margin - text_size(label, 0.9 * self.k, 2)[0], y),
            0.9 * self.k,
            s.color_text,
            2,
        )
        if s.show_hint:
            draw_text(
                frame,
                "Clic gauche : suivant     Clic droit : précédent",
                (s.margin, y + 4),
                0.6,
                s.color_hint,
                1,
            )

    def _blocks(self, content: str) -> list[tuple[str, str]]:
        """Split the content into (kind, text) blocks: p, bullet, formula or gap."""
        blocks = []
        for raw in content.split("\n"):
            if not raw.strip():
                blocks.append(("gap", ""))
            elif raw.startswith("> "):
                blocks.append(("formula", raw[2:].strip()))
            elif raw.startswith("- "):
                blocks.append(("bullet", raw[2:].strip()))
            else:
                blocks.append(("p", raw.strip()))
        return blocks

    def _layout(
        self, blocks: list[tuple[str, str]], scale: float, width: int
    ) -> tuple[list[tuple], int]:
        """Place the blocks one under the other. Returns (drawing operations, total height)."""
        s = self.style
        text_h = text_size("Eg", scale, 2)[1]
        line_h = round(text_h * s.line_spacing)
        f_scale = scale * s.formula_scale_factor
        f_h = text_size("Eg", f_scale, 2)[1]
        ops: list[tuple] = []
        y = 0
        i = 0
        while i < len(blocks):
            kind, text = blocks[i]
            if kind == "gap":
                y += line_h // 2
            elif kind == "formula":
                group = [text]  # consecutive formula lines share one box
                while i + 1 < len(blocks) and blocks[i + 1][0] == "formula":
                    i += 1
                    group.append(blocks[i][1])
                row_h = round(f_h * 1.7)
                box_h = len(group) * row_h + round(f_h * 0.7)
                ops.append(("formula", y, group, f_scale, box_h, row_h))
                y += box_h + line_h // 3
            else:
                indent = 46 if kind == "bullet" else 0
                for k, line in enumerate(wrap_text(text, width - indent, scale)):
                    ops.append((kind, y, line, scale, k == 0, indent, text_h))
                    y += line_h
            i += 1
        return ops, y

    def _draw_body(
        self, frame: NDArray[np.uint8], content: str, width: int, left: int
    ) -> None:
        s = self.style
        blocks = self._blocks(content)
        available = self.board.height - s.body_top - s.footer_h
        scale = s.body_scale
        ops, total = self._layout(blocks, scale, width)
        while (
            total > available and scale > s.min_body_scale
        ):  # too long: shrink the text a little
            scale = round(scale - 0.05, 2)
            ops, total = self._layout(blocks, scale, width)
        for op in ops:
            y0 = s.body_top + op[1]
            if op[0] == "formula":
                _, _, lines, f_scale, box_h, row_h = op
                widest = max(text_size(t, f_scale, 2)[0] for t in lines)
                box_w = min(width, widest + 90)
                x = left + (width - box_w) // 2
                draw_rounded_rect(
                    frame,
                    x,
                    y0,
                    box_w,
                    box_h,
                    14,
                    s.color_formula_fill,
                    s.color_accent,
                    2,
                )
                top = y0 + (box_h - len(lines) * row_h) // 2
                for k, t in enumerate(lines):
                    center = (left + width // 2, top + k * row_h + row_h // 2)
                    draw_text(frame, t, center, f_scale, s.color_title, 2, "center")
            else:
                kind, _, line, line_scale, first, indent, text_h = op
                if kind == "bullet" and first:
                    draw_disk(
                        frame,
                        left + 14,
                        y0 + text_h // 2,
                        max(4, text_h // 5),
                        s.color_accent,
                    )
                draw_text(frame, line, (left + indent, y0), line_scale, s.color_text, 2)

    def _draw_instructions(self, frame: NDArray[np.uint8], content: str) -> None:
        """Instructions on the left, an empty (squared) drawing area on the right."""
        s = self.style
        area = self.draw_area
        self._draw_body(frame, content, area.x - 2 * s.margin + s.margin // 2, s.margin)
        draw_rounded_rect(
            frame, area.x, area.y, area.w, area.h, 18, (255, 255, 255), s.color_accent, 3
        )
        for gx in range(area.x + 40, area.x + area.w - 10, 40):  # faint squared paper
            fill_rect(
                frame, gx, area.y + 6, 1, area.h - 12, (245, 235, 225), alpha=1.0
            )
        for gy in range(area.y + 40, area.y + area.h - 10, 40):
            fill_rect(
                frame, area.x + 6, gy, area.w - 12, 1, (245, 235, 225), alpha=1.0
            )

    def _render_image(
        self, page: LessonPage, index: int, count: int, base_dir: Path | None = None
    ) -> NDArray[np.uint8]:
        s = self.style
        path = Path(page.content)
        if not path.is_absolute():  # next to the lesson file first, then in assets/
            beside = base_dir / path if base_dir is not None else None
            path = (
                beside
                if beside is not None and beside.is_file()
                else self.assets_dir / path
            )
        if (
            self._viewer_path != path
        ):  # a new image: load it (this also resets the zoom)
            try:
                self.viewer.load(str(path))
            except FileNotFoundError:
                frame = self._background.copy()
                self._draw_title(frame, page.title)
                draw_text(
                    frame,
                    f"Image introuvable : {page.content}",
                    (s.margin, s.body_top),
                    1.0,
                    s.color_error,
                    2,
                )
                self._draw_footer(frame, index, count)
                return frame
            self._viewer_path = path
        frame = (
            self.viewer.render().copy()
        )  # copy: the viewer's frame is a cache we must not draw on
        if s.show_chrome:
            fill_rect(frame, 0, 0, self.board.width, round(70 * self.k), (255, 255, 255), alpha=0.8)
            draw_text(frame, page.title, (s.margin // 2, round(16 * self.k)), 1.2 * self.k, s.color_title, 2)
        self._draw_footer(frame, index, count, dark=True)
        return frame
