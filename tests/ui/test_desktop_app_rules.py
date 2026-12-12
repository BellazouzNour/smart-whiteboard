"""Rules of the Qt interface (ui/desktop_app): structure, quit key, file dialogs, primitives."""
from __future__ import annotations

import ast
import os
import shutil
from pathlib import Path

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

UI_DIR = Path(__file__).resolve().parents[2] / "src" / "whiteboard" / "ui"


def test_ui_depends_only_on_common():
    """ARCHITECTURE.md: a subsystem 01-09 imports only ``common`` (never another subsystem)."""
    offenders = []
    for path in UI_DIR.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            for name in names:
                parts = name.split(".")
                if parts[0] == "whiteboard" and len(parts) > 1 and parts[1] not in ("common", "ui"):
                    offenders.append(f"{path.relative_to(UI_DIR)}: {name}")
    assert not offenders, offenders


def test_the_interface_has_no_second_main():
    """One entry point for the Qt interface: app/qt_app.py (``python -m whiteboard``)."""
    for path in (UI_DIR / "desktop_app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        assert not any(isinstance(n, ast.FunctionDef) and n.name == "main" for n in tree.body), path


def test_draw_line_is_the_same_as_the_main_projects():
    pytest.importorskip("PyQt6")
    from whiteboard.drawing.primitives import draw_line as team_draw_line
    from whiteboard.ui.desktop_app.primitives import draw_line

    rng = np.random.default_rng(1)
    for _ in range(100):
        a = np.zeros((80, 120, 3), np.uint8)
        b = a.copy()
        p0, p1 = rng.integers(-20, 140, 2).tolist(), rng.integers(-20, 140, 2).tolist()
        thickness = int(rng.integers(1, 20))
        team_draw_line(a, p0, p1, (1, 2, 3), thickness)
        draw_line(b, p0, p1, (1, 2, 3), thickness)
        assert np.array_equal(a, b)


# ------------------------------------------------------------------ Qt behaviour
@pytest.fixture
def window():
    pytest.importorskip("PyQt6")
    from PyQt6.QtWidgets import QApplication

    from whiteboard.ui.desktop_app.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.resize(1280, 720)
    w.show()
    app.processEvents()
    yield w
    w.close()


def test_q_quits_the_interface(window):
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest

    QTest.keyClick(window, Qt.Key.Key_Q)
    assert not window.isVisible()


def test_q_is_typed_in_a_text_field_and_does_not_quit(window):
    from PyQt6.QtTest import QTest

    field = window.pages["courses"].viewer.find_edit
    field.setFocus()
    QTest.keyClicks(field, "q")
    assert field.text() == "q"
    assert window.isVisible()


def test_import_dialogs_are_not_native(window, monkeypatch, tmp_path):
    """A native dialog can be neither clicked by the hand / remote nor seen on the projector."""
    from PyQt6.QtWidgets import QFileDialog

    seen = []

    def fake_files(*args, **kwargs):
        seen.append(kwargs.get("options"))
        return [], ""

    def fake_dir(*args, **kwargs):
        seen.append(args[3] if len(args) > 3 else kwargs.get("options"))
        return ""

    monkeypatch.setattr(QFileDialog, "getOpenFileNames", fake_files)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", fake_dir)
    window.pages["courses"].import_pdf()
    window.pages["images"].import_images()
    assert len(seen) == 2
    assert all(o is not None and o & QFileDialog.Option.DontUseNativeDialog for o in seen)


def test_import_pdf_copies_and_opens_the_course(window, monkeypatch, tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from PyQt6.QtWidgets import QFileDialog

    from whiteboard.ui.desktop_app.pages import courses

    pdf = tmp_path / "lesson.pdf"
    doc = pymupdf.open()
    for i in range(2):
        doc.new_page().insert_text((72, 100), f"page {i} histogram")
    doc.save(pdf)
    doc.close()
    monkeypatch.setattr(courses, "COURSES_DIR", tmp_path / "courses")
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *a, **k: ([str(pdf)], ""))
    page = window.pages["courses"]
    page.import_pdf()
    assert (tmp_path / "courses" / "lesson.pdf").is_file()
    assert page.in_viewer and page.viewer.source.count == 2
    assert len(page.viewer.source.search("histogram")) == 2
    shutil.rmtree(tmp_path / "courses")


def test_presentation_paints_and_escape_leaves_it_before_quitting(window, monkeypatch, tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest

    pdf = tmp_path / "lesson.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(pdf)
    doc.close()
    window.go("courses")
    window.pages["courses"].open_course(pdf)
    window.start_presentation()
    window.grab()  # paints the page in presentation mode (used to crash)
    QTest.keyClick(window, Qt.Key.Key_Escape)
    assert window.isVisible() and not window.presenting
    QTest.keyClick(window, Qt.Key.Key_Escape)
    assert not window.isVisible()
