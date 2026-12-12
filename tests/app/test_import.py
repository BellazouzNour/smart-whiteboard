"""Importing a PDF or a folder of images from the Documents window (a fake picker, no dialog)."""

import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pytest

from whiteboard.app import AppConfig, Application
from whiteboard.common.types import ClickEvent, ClickKind

ASSETS = Path(__file__).resolve().parents[2] / "assets"


def make_app(tmp_path, picked):
    """An application whose file picker 'chooses' ``picked`` (None = the person cancels)."""
    imported = tmp_path / "imported"
    return Application(
        AppConfig(),
        lesson_dirs=[ASSETS / "lessons", imported],
        import_dir=imported,
        chooser=lambda: picked,
    )


def click_on(app: Application, control_id: str) -> None:
    control = next(c for c in app.ui.controls_for(app.ui.screen) if c.id == control_id)
    xy = (control.rect.x + control.rect.w / 2, control.rect.y + control.rect.h / 2)
    app.click(ClickEvent(ClickKind.LEFT, xy, time.monotonic()))


def make_pdf(path: Path, pages: int) -> None:
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    for number in range(pages):
        doc.new_page(width=595, height=842).insert_text(
            (72, 100), f"Page {number + 1}", fontsize=40
        )
    doc.save(path)
    doc.close()


def test_folder_of_images_becomes_a_lesson(tmp_path):
    folder = tmp_path / "my photos"
    folder.mkdir()
    for name in ("a.png", "b.png"):
        cv2.imwrite(str(folder / name), np.full((200, 300, 3), 120, np.uint8))
    app = make_app(tmp_path, folder)
    before = len(app.workspace.library)
    app.apply(["documents:import"])
    assert len(app.workspace.library) == before + 1
    assert any(
        info.path.name == "my photos" and info.pages == 2
        for info in app.workspace.library
    )


def test_pdf_becomes_a_lesson_with_one_page_per_pdf_page(tmp_path):
    pdf = tmp_path / "course.pdf"
    make_pdf(pdf, pages=3)
    app = make_app(tmp_path, pdf)
    before = len(app.workspace.library)
    app.apply(["documents:import"])
    assert len(app.workspace.library) == before + 1
    imported = next(info for info in app.workspace.library if info.pages == 3)
    assert (imported.path / "page-001.png").is_file()


def test_pdf_pages_are_shown_whole_in_the_lesson_window(tmp_path):
    pdf = tmp_path / "course.pdf"
    make_pdf(pdf, pages=2)
    app = make_app(tmp_path, pdf)
    app.apply(["documents:import"])
    index = next(i for i, info in enumerate(app.workspace.library) if info.pages == 2)
    app.apply([f"lesson:open:{index}"])
    click_on(app, "lesson")
    assert app.workspace.lesson.current.kind == "image"
    assert app.workspace.prepare_frame() is not None
    area = app.ui.content_area
    renderer = (
        app.workspace._image_page_renderer
    )  # the one without margins, sized as the window
    assert (renderer.board.width, renderer.board.height) == (area.w, area.h)


def test_text_lessons_do_not_need_the_image_page_renderer(tmp_path):
    app = make_app(tmp_path, None)
    click_on(app, "lesson")
    app.workspace.prepare_frame()
    assert app.workspace.lesson.current.kind == "text"
    assert app.workspace._image_page_renderer is None


def test_cancelled_picker_changes_nothing(tmp_path):
    app = make_app(tmp_path, None)
    before = len(app.workspace.library)
    app.apply(["documents:import"])
    assert len(app.workspace.library) == before


def test_broken_pdf_is_reported_not_fatal(tmp_path):
    pytest.importorskip("pymupdf")
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"this is not a pdf")
    app = make_app(tmp_path, broken)
    before = len(app.workspace.library)
    app.apply(["documents:import"])  # logged, no crash
    assert len(app.workspace.library) == before
    assert not (tmp_path / "imported" / "broken").exists()  # nothing half-made is left


def test_missing_pdf_library_is_reported_not_fatal(tmp_path, monkeypatch):
    pdf = tmp_path / "course.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    monkeypatch.setitem(sys.modules, "pymupdf", None)  # makes `import pymupdf` fail
    app = make_app(tmp_path, pdf)
    before = len(app.workspace.library)
    app.apply(["documents:import"])
    assert len(app.workspace.library) == before