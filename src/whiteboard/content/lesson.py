"""Lesson: an ordered list of pages with navigation (subsystem 09)."""

# ruff: noqa: TRY004  (a malformed lesson file raises ValueError on purpose, as documented in from_file)

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

PAGE_KINDS = ("text", "image", "draw")


@dataclass(frozen=True)
class LessonPage:
    """One page of the lesson.

    ``kind`` is ``"text"`` (``content`` is the text), ``"image"`` (``content`` is an image
    path, relative to ``assets/`` or absolute) or ``"draw"`` (``content`` is the instruction
    shown beside the drawing area).
    """

    title: str
    kind: str
    content: str

    def __post_init__(self) -> None:
        if self.kind not in PAGE_KINDS:
            raise ValueError(
                f"page kind must be one of {PAGE_KINDS}, got {self.kind!r}"
            )
        if self.kind == "image" and not self.content.strip():
            raise ValueError(
                f"image page {self.title!r} needs an image path as content"
            )


class Lesson:
    """A sequence of pages. ``next`` and ``previous`` stop at the ends (no wrap-around)."""

    def __init__(self, pages: list[LessonPage], title: str = "") -> None:
        if not pages:
            raise ValueError("a lesson needs at least one page")
        self.title = title
        self.base_dir: Path | None = (
            None  # folder of the lesson file: image paths are also looked up there
        )
        self._pages = list(pages)
        self._index = 0

    @property
    def pages(self) -> list[LessonPage]:
        return list(self._pages)

    @property
    def count(self) -> int:
        return len(self._pages)

    @property
    def index(self) -> int:
        """Index of the current page (0-based)."""
        return self._index

    @property
    def current(self) -> LessonPage:
        return self._pages[self._index]

    @property
    def at_start(self) -> bool:
        return self._index == 0

    @property
    def at_end(self) -> bool:
        return self._index == len(self._pages) - 1

    def next(self) -> LessonPage:
        """Go to the next page (stays on the last page) and return the current page."""
        if not self.at_end:
            self._index += 1
        return self.current

    def previous(self) -> LessonPage:
        """Go to the previous page (stays on the first page) and return the current page."""
        if not self.at_start:
            self._index -= 1
        return self.current

    def goto(self, index: int) -> LessonPage:
        """Go to page ``index`` (0-based). Raises ``IndexError`` if it does not exist."""
        if not 0 <= index < len(self._pages):
            raise IndexError(
                f"page {index} does not exist (the lesson has {len(self._pages)} pages)"
            )
        self._index = index
        return self.current

    def restart(self) -> LessonPage:
        """Back to the first page."""
        return self.goto(0)

    @classmethod
    def from_file(cls, path: str | Path) -> Lesson:
        """Load a lesson from a JSON file (UTF-8).

        Format: ``{"title": "...", "pages": [{"title": "...", "kind": "text", "content": "..."}]}``.
        ``content`` may be a string or a list of lines (joined with newlines).
        Raises ``FileNotFoundError`` if the file is missing and ``ValueError`` if it is malformed.
        """
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(f"lesson file not found: {path}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (
            json.JSONDecodeError
        ) as error:  # a ValueError subclass, with a clearer message
            raise ValueError(f"{path.name} is not valid JSON: {error}") from error
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("pages"), list)
            or not data["pages"]
        ):
            raise ValueError(
                f"{path.name}: expected an object with a non-empty 'pages' list"
            )
        pages = []
        for number, raw in enumerate(data["pages"], start=1):
            if not isinstance(raw, dict):
                raise ValueError(f"{path.name}: page {number} must be an object")
            content = raw.get("content", "")
            if isinstance(content, list):
                content = "\n".join(str(line) for line in content)
            if not isinstance(raw.get("title"), str) or not isinstance(
                raw.get("kind"), str
            ):
                raise ValueError(
                    f"{path.name}: page {number} needs a 'title' and a 'kind' (strings)"
                )
            if not isinstance(content, str):
                raise ValueError(
                    f"{path.name}: page {number}: 'content' must be a string or a list of lines"
                )
            try:
                pages.append(LessonPage(raw["title"], raw["kind"], content))
            except ValueError as error:
                raise ValueError(f"{path.name}: page {number}: {error}") from error
        lesson = cls(pages, title=str(data.get("title", "")))
        lesson.base_dir = path.parent
        return lesson
