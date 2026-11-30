"""Tests for LessonPage, Lesson (navigation, loading) and the real Pythagoras lesson."""

import json
from pathlib import Path

import numpy as np
import pytest

from whiteboard.common.types import BoardSpec
from whiteboard.content import Lesson, LessonPage, LessonRenderer

REPO = Path(__file__).resolve().parents[2]
REAL_LESSON = REPO / "assets" / "lessons" / "pythagore.json"


def pages(n=3):
    return [LessonPage(f"Page {i}", "text", f"text {i}") for i in range(n)]


def write(tmp_path, data):
    path = tmp_path / "lesson.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# ---- LessonPage ---------------------------------------------------------------
def test_valid_page_kinds():
    for kind in ("text", "image", "draw"):
        assert LessonPage("t", kind, "x").kind == kind


def test_invalid_page_kind_and_empty_image_path_rejected():
    with pytest.raises(ValueError):
        LessonPage("t", "video", "x")
    with pytest.raises(ValueError):
        LessonPage("t", "image", "   ")


# ---- navigation ---------------------------------------------------------------
def test_starts_on_the_first_page():
    lesson = Lesson(pages())
    assert (
        lesson.index == 0
        and lesson.count == 3
        and lesson.at_start
        and not lesson.at_end
    )


def test_next_and_previous_move_one_page():
    lesson = Lesson(pages())
    assert lesson.next().title == "Page 1"
    assert lesson.next().title == "Page 2" and lesson.at_end
    assert lesson.previous().title == "Page 1"


def test_navigation_stops_at_both_ends():
    lesson = Lesson(pages(2))
    assert lesson.previous().title == "Page 0" and lesson.index == 0
    lesson.next()
    assert lesson.next().title == "Page 1" and lesson.index == 1


def test_goto_and_restart():
    lesson = Lesson(pages(4))
    assert lesson.goto(3).title == "Page 3"
    assert lesson.restart().title == "Page 0"


def test_goto_outside_the_lesson_raises_and_keeps_the_page():
    lesson = Lesson(pages(3))
    lesson.goto(1)
    for bad in (-1, 3, 99):
        with pytest.raises(IndexError):
            lesson.goto(bad)
    assert lesson.index == 1


def test_one_page_lesson_is_at_start_and_end():
    lesson = Lesson(pages(1))
    assert lesson.at_start and lesson.at_end
    assert lesson.next().title == "Page 0" and lesson.previous().title == "Page 0"


def test_empty_lesson_rejected_and_pages_are_copied():
    with pytest.raises(ValueError):
        Lesson([])
    source = pages(2)
    lesson = Lesson(source)
    source.append(LessonPage("extra", "text", ""))
    lesson.pages.append(LessonPage("extra", "text", ""))
    assert lesson.count == 2


# ---- from_file ----------------------------------------------------------------
def test_from_file_reads_pages_and_title(tmp_path):
    path = write(
        tmp_path,
        {"title": "Cours", "pages": [{"title": "A", "kind": "text", "content": "x"}]},
    )
    lesson = Lesson.from_file(path)
    assert (
        lesson.title == "Cours" and lesson.count == 1 and lesson.current.content == "x"
    )


def test_from_file_joins_a_list_of_lines_and_reads_accents(tmp_path):
    data = {
        "pages": [
            {"title": "Théorème", "kind": "text", "content": ["ligne 1", "ligne é"]}
        ]
    }
    lesson = Lesson.from_file(write(tmp_path, data))
    assert (
        lesson.current.content == "ligne 1\nligne é"
        and lesson.current.title == "Théorème"
    )


def test_from_file_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        Lesson.from_file(tmp_path / "nope.json")


def test_from_file_not_json(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{ not json", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        Lesson.from_file(path)


@pytest.mark.parametrize(
    "data",
    [[], {}, {"pages": []}, {"pages": "x"}, {"pages": [5]}, {"pages": [{"kind": "text"}]},
     {"pages": [{"title": "t"}]}, {"pages": [{"title": "t", "kind": "text", "content": 3}]}],
)  # fmt: skip
def test_from_file_malformed_structures(tmp_path, data):
    with pytest.raises(ValueError):
        Lesson.from_file(write(tmp_path, data))


def test_from_file_error_names_the_page(tmp_path):
    data = {
        "pages": [
            {"title": "ok", "kind": "text", "content": "x"},
            {"title": "bad", "kind": "movie", "content": "x"},
        ]
    }
    with pytest.raises(ValueError, match="page 2"):
        Lesson.from_file(write(tmp_path, data))


def test_from_file_image_page_needs_a_path(tmp_path):
    with pytest.raises(ValueError, match="page 1"):
        Lesson.from_file(
            write(tmp_path, {"pages": [{"title": "t", "kind": "image", "content": ""}]})
        )


# ---- the real lesson ------------------------------------------------------------
def test_real_lesson_has_a_coherent_structure():
    lesson = Lesson.from_file(REAL_LESSON)
    kinds = [p.kind for p in lesson.pages]
    assert lesson.count >= 6 and {"text", "image", "draw"} <= set(kinds)
    assert kinds[0] == "text"  # starts with an introduction
    assert all(p.title.strip() for p in lesson.pages)
    assert any(
        "BC² = AB² + AC²" in p.content for p in lesson.pages
    )  # the theorem is stated


def test_every_image_of_the_real_lesson_exists():
    lesson = Lesson.from_file(REAL_LESSON)
    for page in lesson.pages:
        if page.kind == "image":
            assert (REPO / "assets" / page.content).is_file(), page.content


def test_every_page_of_the_real_lesson_renders():
    lesson = Lesson.from_file(REAL_LESSON)
    renderer = LessonRenderer(BoardSpec())
    frames = []
    for _ in range(lesson.count):
        frame = renderer.render(lesson)
        assert frame.shape == (720, 1280, 3) and frame.dtype == np.uint8
        frames.append(frame.copy())
        lesson.next()
    assert (
        len({f.tobytes() for f in frames}) == lesson.count
    )  # no two pages look identical


def test_the_numbers_of_the_lesson_are_correct():
    # Examples of the lesson: 3-4-5 and 5-12-13 right triangles.
    assert 3**2 + 4**2 == 5**2 and 16 + 9 == 25 and 25**0.5 == 5
    assert 13**2 - 5**2 == 12**2 == 144 and 169 - 25 == 144 and 144**0.5 == 12
