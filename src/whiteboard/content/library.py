"""The library of lessons: find them, turn an image folder into a lesson, import a folder (subsystem 09).

A lesson can be:
* a ``.json`` file (see ``Lesson.from_file``), possibly mixing text pages and images;
* a **folder of images**: every image is one page, in natural order (``slide2`` before ``slide10``).
  This is what a teacher gets by exporting a presentation as pictures.
"""

from __future__ import annotations

import logging
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from .lesson import Lesson, LessonPage

log = logging.getLogger(__name__)

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")
DEFAULT_LESSON_DIRS = (
    Path(__file__).resolve().parents[3]
    / "assets"
    / "lessons",  # lessons shipped with the project
    Path(__file__).resolve().parents[3] / "lessons",  # lessons imported by the user
)
USER_LESSONS_DIR = DEFAULT_LESSON_DIRS[1]


@dataclass(frozen=True)
class LessonInfo:
    """One lesson found in a lessons folder."""

    title: str
    pages: int
    path: Path  # the .json file or the folder of images
    is_folder: bool


def natural_key(name: str) -> list[object]:
    """Sort key where numbers compare as numbers: ``slide2`` comes before ``slide10``."""
    return [
        int(part) if part.isdigit() else part.lower()
        for part in re.split(r"(\d+)", name)
    ]


def _images_in(folder: Path) -> list[Path]:
    files = [
        p
        for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    ]
    return sorted(files, key=lambda p: natural_key(p.name))


def _pretty(stem: str) -> str:
    """``my_slide-1`` -> ``My slide 1`` (used for the title of a page or of a lesson)."""
    text = re.sub(r"[_\-]+", " ", stem).strip()
    return text[:1].upper() + text[1:] if text else stem


def lesson_from_folder(folder: str | Path, title: str | None = None) -> Lesson:
    """Build a lesson from a folder of images: one image page per picture, in natural order.

    Raises ``FileNotFoundError`` if the folder does not exist and ``ValueError`` if it holds no image.
    """
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"lesson folder not found: {folder}")
    images = _images_in(folder)
    if not images:
        raise ValueError(
            f"no image found in {folder} (supported: {', '.join(IMAGE_EXTENSIONS)})"
        )
    pages = [LessonPage(_pretty(p.stem), "image", str(p.resolve())) for p in images]
    return Lesson(pages, title=title or _pretty(folder.name))


def load_lesson(info: LessonInfo) -> Lesson:
    """Open a lesson found by ``scan_lessons``."""
    return (
        lesson_from_folder(info.path) if info.is_folder else Lesson.from_file(info.path)
    )


def scan_lessons(
    folders: tuple[Path, ...] | list[Path] = DEFAULT_LESSON_DIRS,
) -> list[LessonInfo]:
    """List the lessons of several folders (missing folders are ignored).

    In each folder: every ``.json`` file that is a valid lesson, and every sub-folder that holds at
    least one image. Broken files are skipped (and logged), never fatal. The result keeps the order
    of ``folders`` and sorts each folder by name.
    """
    found: list[LessonInfo] = []
    for root in folders:
        root = Path(root)
        if not root.is_dir():
            continue
        for entry in sorted(root.iterdir(), key=lambda p: natural_key(p.name)):
            try:
                if entry.is_file() and entry.suffix.lower() == ".json":
                    lesson = Lesson.from_file(entry)
                    found.append(
                        LessonInfo(
                            lesson.title or _pretty(entry.stem),
                            lesson.count,
                            entry,
                            False,
                        )
                    )
                elif entry.is_dir() and _images_in(entry):
                    found.append(
                        LessonInfo(
                            _pretty(entry.name), len(_images_in(entry)), entry, True
                        )
                    )
            except (ValueError, OSError) as error:
                log.warning("skipping %s: %s", entry, error)
    return found


def import_folder(
    source: str | Path, lessons_dir: str | Path = USER_LESSONS_DIR
) -> LessonInfo:
    """Copy a folder of images into the lessons folder and return the new lesson.

    Only the images are copied. If a lesson with the same name exists, a number is added
    (``Fractions``, ``Fractions (2)``...). Raises ``FileNotFoundError`` / ``ValueError`` like
    ``lesson_from_folder`` and leaves nothing behind when it fails.
    """
    source = Path(source)
    if not source.is_dir():
        raise FileNotFoundError(f"folder not found: {source}")
    images = _images_in(source)
    if not images:
        raise ValueError(
            f"no image found in {source} (supported: {', '.join(IMAGE_EXTENSIONS)})"
        )
    lessons_dir = Path(lessons_dir)
    lessons_dir.mkdir(parents=True, exist_ok=True)
    target = lessons_dir / source.name
    number = 2
    while target.exists():
        target = lessons_dir / f"{source.name} ({number})"
        number += 1
    target.mkdir()
    try:
        for image in images:
            shutil.copy2(image, target / image.name)
    except OSError:
        shutil.rmtree(target, ignore_errors=True)  # do not leave a half-copied lesson
        raise
    return LessonInfo(_pretty(target.name), len(images), target, True)


def choose_folder_dialog(title: str = "Choose a folder of images") -> Path | None:
    """Open the system folder picker (mouse and keyboard of the computer). None if cancelled or unavailable.

    The picker is a normal Windows window: it is used on the computer before the lesson, not with
    the hand pointer.
    """
    try:
        import tkinter
        from tkinter import filedialog

        root = tkinter.Tk()
    except Exception:  # noqa: BLE001  (tkinter raises many kinds of errors: missing module, no display...)
        log.warning("the folder picker is not available on this computer")
        return None
    try:
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askdirectory(title=title, parent=root)
    finally:
        root.destroy()
    return Path(chosen) if chosen else None


PDF_RENDER_LONG_SIDE = 2400  # pixels of the longest side of a page: sharp when zoomed, light in memory
PDF_MAX_PAGES = 200


def import_pdf(
    source: str | Path,
    lessons_dir: str | Path = USER_LESSONS_DIR,
    long_side: int = PDF_RENDER_LONG_SIDE,
) -> LessonInfo:
    """Turn a PDF into a lesson: one PNG per page in a new folder of the lessons folder.

    Every page is drawn so that its longest side is ``long_side`` pixels, whatever the page size
    (A4, 16:9 slides...), so the result is never huge nor blurry. Needs PyMuPDF
    (``pip install pymupdf``). Raises ``FileNotFoundError`` / ``ValueError`` / ``RuntimeError`` and
    leaves nothing behind when it fails.
    """
    source = Path(source)
    if not source.is_file():
        raise FileNotFoundError(f"PDF not found: {source}")
    try:
        import pymupdf as fitz  # PyMuPDF (older versions: ``import fitz``)
    except ImportError as error:
        raise RuntimeError("PDF import needs PyMuPDF: pip install pymupdf") from error
    try:
        doc = fitz.open(source)
    except Exception as error:  # noqa: BLE001  (PyMuPDF raises its own error types)
        raise ValueError(f"cannot open {source.name}: {error}") from error
    with doc:
        count = min(doc.page_count, PDF_MAX_PAGES)
        if count == 0 or doc.needs_pass:
            raise ValueError(f"{source.name} is empty or protected by a password")
        lessons_dir = Path(lessons_dir)
        lessons_dir.mkdir(parents=True, exist_ok=True)
        target = lessons_dir / source.stem
        number = 2
        while target.exists():
            target = lessons_dir / f"{source.stem} ({number})"
            number += 1
        target.mkdir()
        try:
            for index in range(count):
                page = doc[index]
                zoom = long_side / max(page.rect.width, page.rect.height)
                pixmap = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
                pixmap.save(target / f"page-{index + 1:03d}.png")
        except Exception:
            shutil.rmtree(target, ignore_errors=True)  # do not leave a half-made lesson
            raise
    return LessonInfo(_pretty(target.name), count, target, True)


def choose_pdf_dialog(title: str = "Choose a PDF") -> Path | None:
    """Open the system file picker for a PDF (like ``choose_folder_dialog``). None if cancelled."""
    try:
        import tkinter
        from tkinter import filedialog

        root = tkinter.Tk()
    except Exception:  # noqa: BLE001
        log.warning("the file picker is not available on this computer")
        return None
    try:
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askopenfilename(
            title=title, parent=root, filetypes=[("PDF", "*.pdf")]
        )
    finally:
        root.destroy()
    return Path(chosen) if chosen else None


def import_any(source: str | Path, lessons_dir: str | Path = USER_LESSONS_DIR) -> LessonInfo:
    """Import a PDF (``import_pdf``) or a folder of images (``import_folder``)."""
    if Path(source).suffix.lower() == ".pdf":
        return import_pdf(source, lessons_dir)
    return import_folder(source, lessons_dir)


def choose_import_dialog() -> Path | None:
    """Ask "PDF or folder of images?", then open the matching picker. None if cancelled."""
    try:
        import tkinter
        from tkinter import filedialog, messagebox

        root = tkinter.Tk()
    except Exception:  # noqa: BLE001
        log.warning("the file picker is not available on this computer")
        return None
    try:
        root.withdraw()
        root.attributes("-topmost", True)
        is_pdf = messagebox.askyesnocancel(
            "Import", "Import a PDF?\n\nYes = PDF file\nNo = folder of images", parent=root
        )
        if is_pdf is None:
            return None
        if is_pdf:
            chosen = filedialog.askopenfilename(
                title="Choose a PDF", parent=root, filetypes=[("PDF", "*.pdf")]
            )
        else:
            chosen = filedialog.askdirectory(title="Choose a folder of images", parent=root)
    finally:
        root.destroy()
    return Path(chosen) if chosen else None
