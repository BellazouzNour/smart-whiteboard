"""Tests for the library of lessons: folders of images, scanning, importing, relative image paths."""

import json
import shutil
import sys

import cv2
import numpy as np
import pytest

from whiteboard.common.types import BoardSpec
from whiteboard.content import (
    DEFAULT_LESSON_DIRS,
    Lesson,
    LessonRenderer,
    choose_folder_dialog,
    import_folder,
    lesson_from_folder,
    load_lesson,
    scan_lessons,
)
from whiteboard.content.library import natural_key


def png(path, color=(0, 0, 255), size=(72, 128)):
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), np.full((*size, 3), color, dtype=np.uint8))
    return path


def slides(folder, names=("slide1.png", "slide2.png", "slide10.png")):
    for name in names:
        png(folder / name)
    return folder


def write_json(path, title="Lesson", pages=1):
    data = {
        "title": title,
        "pages": [
            {"title": f"p{i}", "kind": "text", "content": "x"} for i in range(pages)
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# ---- natural order ------------------------------------------------------------------
def test_natural_sort_puts_slide2_before_slide10():
    names = ["slide10.png", "slide2.png", "Slide1.png", "slide3.png"]
    assert sorted(names, key=natural_key) == [
        "Slide1.png",
        "slide2.png",
        "slide3.png",
        "slide10.png",
    ]


# ---- lesson_from_folder -------------------------------------------------------------
def test_each_image_becomes_an_image_page_in_natural_order(tmp_path):
    lesson = lesson_from_folder(slides(tmp_path / "Fractions"))
    assert lesson.count == 3 and all(p.kind == "image" for p in lesson.pages)
    assert [p.title for p in lesson.pages] == ["Slide1", "Slide2", "Slide10"]
    assert lesson.title == "Fractions"


def test_pages_hold_absolute_paths_that_exist(tmp_path):
    lesson = lesson_from_folder(slides(tmp_path / "L"))
    for page in lesson.pages:
        assert (tmp_path / "L").resolve() in __import__("pathlib").Path(
            page.content
        ).parents


def test_only_images_count_and_extensions_are_case_insensitive(tmp_path):
    folder = slides(tmp_path / "L", ("a.png", "B.JPG"))
    (folder / "notes.txt").write_text("hello")
    (folder / "sub").mkdir()
    png(
        folder / "sub" / "hidden.png"
    )  # images of sub-folders are not part of the lesson
    assert lesson_from_folder(folder).count == 2


def test_custom_title_and_pretty_page_titles(tmp_path):
    folder = slides(tmp_path / "my_course", ("intro_to-fractions.png",))
    lesson = lesson_from_folder(folder, title="Maths")
    assert lesson.title == "Maths" and lesson.current.title == "Intro to fractions"
    assert lesson_from_folder(folder).title == "My course"


def test_folder_errors(tmp_path):
    with pytest.raises(FileNotFoundError):
        lesson_from_folder(tmp_path / "nope")
    (tmp_path / "empty").mkdir()
    with pytest.raises(ValueError, match="no image"):
        lesson_from_folder(tmp_path / "empty")


def test_a_folder_lesson_renders_page_by_page(tmp_path):
    folder = tmp_path / "L"
    png(folder / "a.png", (0, 0, 255))
    png(folder / "b.png", (255, 0, 0))
    lesson = lesson_from_folder(folder)
    renderer = LessonRenderer(BoardSpec(1280, 720))
    first = renderer.render(lesson).copy()
    lesson.next()
    second = renderer.render(lesson)
    assert tuple(first[400, 640]) == (0, 0, 255) and tuple(second[400, 640]) == (
        255,
        0,
        0,
    )


# ---- scan_lessons ---------------------------------------------------------------------
def test_scan_finds_json_lessons_and_image_folders(tmp_path):
    write_json(tmp_path / "pythagore.json", "Pythagore", 4)
    slides(tmp_path / "Fractions")
    infos = scan_lessons([tmp_path])
    assert [(i.title, i.pages, i.is_folder) for i in infos] == [
        ("Fractions", 3, True),
        ("Pythagore", 4, False),
    ]


def test_scan_skips_broken_files_empty_folders_and_other_files(tmp_path):
    (tmp_path / "broken.json").write_text("{ not json")
    write_json(tmp_path / "ok.json", "Ok")
    (tmp_path / "empty").mkdir()
    (tmp_path / "readme.txt").write_text("hi")
    (tmp_path / "wrong.json").write_text(json.dumps({"pages": []}))
    assert [i.title for i in scan_lessons([tmp_path])] == ["Ok"]


def test_scan_ignores_missing_folders_and_keeps_the_order_of_folders(tmp_path):
    first, second = tmp_path / "builtin", tmp_path / "user"
    write_json(first / "z.json", "Zebra")
    write_json(second / "a.json", "Apple")
    titles = [i.title for i in scan_lessons([first, tmp_path / "missing", second])]
    assert titles == ["Zebra", "Apple"]


def test_scan_title_falls_back_to_the_file_name(tmp_path):
    (tmp_path / "my_lesson.json").write_text(
        json.dumps({"pages": [{"title": "t", "kind": "text", "content": ""}]})
    )
    assert scan_lessons([tmp_path])[0].title == "My lesson"


def test_the_default_folders_contain_the_pythagoras_lesson():
    infos = scan_lessons(DEFAULT_LESSON_DIRS)
    assert "Le théorème de Pythagore" in [i.title for i in infos]
    info = next(i for i in infos if i.path.name == "pythagore.json")
    assert info.pages == 9 and not info.is_folder


def test_load_lesson_opens_both_kinds(tmp_path):
    write_json(tmp_path / "a.json", "A", 2)
    slides(tmp_path / "B")
    by_name = {i.path.name: i for i in scan_lessons([tmp_path])}
    assert (
        load_lesson(by_name["a.json"]).count == 2
        and load_lesson(by_name["B"]).count == 3
    )


# ---- import_folder ----------------------------------------------------------------------
def test_import_copies_only_the_images_and_returns_the_lesson(tmp_path):
    source = slides(tmp_path / "src" / "Fractions")
    (source / "notes.txt").write_text("not copied")
    info = import_folder(source, tmp_path / "lessons")
    assert info.pages == 3 and info.is_folder and info.title == "Fractions"
    assert sorted(p.name for p in info.path.iterdir()) == [
        "slide1.png",
        "slide10.png",
        "slide2.png",
    ]
    assert (source / "slide1.png").is_file()  # the source is untouched


def test_imported_lesson_shows_up_in_the_scan(tmp_path):
    import_folder(slides(tmp_path / "src" / "Fractions"), tmp_path / "lessons")
    assert [i.title for i in scan_lessons([tmp_path / "lessons"])] == ["Fractions"]


def test_import_creates_the_lessons_folder_when_missing(tmp_path):
    info = import_folder(slides(tmp_path / "Fractions"), tmp_path / "deep" / "lessons")
    assert info.path.is_dir()


def test_importing_the_same_name_twice_keeps_both(tmp_path):
    source = slides(tmp_path / "src" / "Fractions")
    names = [import_folder(source, tmp_path / "lessons").path.name for _ in range(3)]
    assert names == ["Fractions", "Fractions (2)", "Fractions (3)"]


def test_import_errors_leave_nothing_behind(tmp_path):
    lessons = tmp_path / "lessons"
    with pytest.raises(FileNotFoundError):
        import_folder(tmp_path / "nope", lessons)
    (tmp_path / "empty").mkdir()
    (tmp_path / "empty" / "readme.txt").write_text("x")
    with pytest.raises(ValueError, match="no image"):
        import_folder(tmp_path / "empty", lessons)
    assert not lessons.exists() or not any(lessons.iterdir())


def test_a_failed_copy_removes_the_half_copied_lesson(tmp_path, monkeypatch):
    source = slides(tmp_path / "src" / "Fractions")
    real_copy = shutil.copy2
    calls = []

    def flaky(src, dst):
        calls.append(src)
        if len(calls) == 2:  # the second picture cannot be copied
            raise OSError("disk full")
        return real_copy(src, dst)

    monkeypatch.setattr("whiteboard.content.library.shutil.copy2", flaky)
    with pytest.raises(OSError, match="disk full"):
        import_folder(source, tmp_path / "lessons")
    assert not (tmp_path / "lessons" / "Fractions").exists()


# ---- relative image paths of a json lesson ------------------------------------------------
def test_images_next_to_the_json_file_are_found(tmp_path):
    png(tmp_path / "pic.png", (0, 255, 0))
    data = {"pages": [{"title": "p", "kind": "image", "content": "pic.png"}]}
    (tmp_path / "lesson.json").write_text(json.dumps(data), encoding="utf-8")
    lesson = Lesson.from_file(tmp_path / "lesson.json")
    assert lesson.base_dir == tmp_path
    frame = LessonRenderer(
        BoardSpec(1280, 720), assets_dir=tmp_path / "elsewhere"
    ).render(lesson)
    assert tuple(frame[400, 640]) == (0, 255, 0)


def test_images_are_still_looked_up_in_assets_when_not_next_to_the_file(tmp_path):
    assets = tmp_path / "assets"
    png(assets / "images" / "pic.png", (255, 0, 0))
    data = {"pages": [{"title": "p", "kind": "image", "content": "images/pic.png"}]}
    (tmp_path / "lessons").mkdir()
    (tmp_path / "lessons" / "l.json").write_text(json.dumps(data), encoding="utf-8")
    lesson = Lesson.from_file(tmp_path / "lessons" / "l.json")
    assert tuple(
        LessonRenderer(BoardSpec(1280, 720), assets_dir=assets).render(lesson)[400, 640]
    ) == (255, 0, 0)


# ---- the system folder picker ---------------------------------------------------------------
def test_folder_picker_returns_none_when_tkinter_is_not_available(monkeypatch):
    monkeypatch.setitem(sys.modules, "tkinter", None)  # makes "import tkinter" fail
    assert choose_folder_dialog() is None
