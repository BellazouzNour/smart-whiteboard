"""Tests for LessonRenderer (text, image and draw pages) and wrap_text."""

import cv2
import numpy as np
import pytest

from whiteboard.common.drawing import text_size
from whiteboard.common.types import BoardSpec
from whiteboard.content import (
    Lesson,
    LessonPage,
    LessonRenderer,
    LessonStyle,
    wrap_text,
)

BOARD = BoardSpec(1280, 720)
STYLE = LessonStyle()


def one_page(kind="text", content="Bonjour", title="Titre"):
    return Lesson([LessonPage(title, kind, content)])


def has_color(frame, color):
    return bool((frame == np.array(color, dtype=np.uint8)).all(axis=2).any())


def picture(path, color=(0, 0, 255), size=(100, 200)):
    img = np.full((*size, 3), color, dtype=np.uint8)
    cv2.imwrite(str(path), img)


# ---- wrap_text ---------------------------------------------------------------------
def test_wrapped_lines_fit_the_width():
    text = "Dans un triangle rectangle, le carré de l'hypoténuse est égal à la somme des carrés."
    lines = wrap_text(text, 400, 1.0)
    assert len(lines) > 1
    assert all(text_size(line, 1.0, 2)[0] <= 400 for line in lines)
    assert " ".join(lines) == text  # nothing lost or reordered


def test_paragraphs_and_empty_lines_are_kept():
    assert wrap_text("a\n\nb", 1000, 1.0) == ["a", "", "b"]
    assert wrap_text("", 1000, 1.0) == [""]


def test_a_word_wider_than_the_width_gets_its_own_line():
    lines = wrap_text("petit anticonstitutionnellement petit", 60, 1.0)
    assert "anticonstitutionnellement" in lines


def test_extra_spaces_are_ignored_when_wrapping():
    assert wrap_text("a    b", 1000, 1.0) == ["a b"]


# ---- text pages ---------------------------------------------------------------------
def test_text_page_has_the_board_size_and_some_text():
    frame = LessonRenderer(BOARD).render(one_page())
    assert frame.shape == (720, 1280, 3) and frame.dtype == np.uint8
    top = frame[40:130, 60:700]  # the title area
    assert top.max() > 200  # white title text on a dark background


def test_different_pages_look_different():
    r = LessonRenderer(BOARD)
    assert not np.array_equal(
        r.render(one_page(content="un")), r.render(one_page(content="deux"))
    )


def test_text_pages_are_cached():
    r = LessonRenderer(BOARD)
    lesson = one_page()
    assert r.render(lesson) is r.render(lesson)


def test_formula_lines_are_drawn_in_a_box_and_bullets_have_a_dot():
    r = LessonRenderer(BOARD)
    frame = r.render(one_page(content="> BC² = AB² + AC²\n> BC² = 16 + 9\n- une puce"))
    assert has_color(frame, STYLE.color_formula_fill)
    assert has_color(frame, STYLE.color_accent)


def test_consecutive_formula_lines_share_one_box():
    r = LessonRenderer(BOARD)
    ops, _ = r._layout(r._blocks("> a\n> b\n> c"), 1.2, 1000)
    assert [op[0] for op in ops] == ["formula"] and ops[0][2] == ["a", "b", "c"]


def test_a_blank_line_separates_two_formula_boxes():
    r = LessonRenderer(BOARD)
    ops, _ = r._layout(r._blocks("> a\n\n> b"), 1.2, 1000)
    assert [op[0] for op in ops] == ["formula", "formula"]


def test_long_text_shrinks_to_fit_and_does_not_crash():
    r = LessonRenderer(BOARD)
    long_text = "\n".join(f"ligne numéro {i} du cours" for i in range(14))
    _, height_big = r._layout(r._blocks(long_text), STYLE.body_scale, 1100)
    available = 720 - STYLE.body_top - STYLE.footer_h
    assert height_big > available  # too long at the normal size...
    assert r.render(one_page(content=long_text)).shape == (
        720,
        1280,
        3,
    )  # ...but rendered anyway


def test_empty_content_and_empty_title_render():
    r = LessonRenderer(BOARD)
    assert r.render(one_page(content="", title="")).shape == (720, 1280, 3)


def test_small_board_is_supported():
    r = LessonRenderer(BoardSpec(640, 480))
    assert r.render(one_page(content="- a\n> b\ntexte")).shape == (480, 640, 3)
    area = r.draw_area
    assert (
        area.w > 0 and area.h > 0 and area.x + area.w <= 640 and area.y + area.h <= 480
    )


def test_no_hint_by_default_and_hint_can_be_turned_on():
    assert LessonStyle().show_hint is False
    plain = LessonRenderer(BOARD).render(one_page())
    with_hint = LessonRenderer(BOARD, style=LessonStyle(show_hint=True)).render(
        one_page()
    )
    assert not np.array_equal(plain, with_hint)


def test_without_chrome_there_is_no_page_number_and_no_title_bar(tmp_path):
    style = LessonStyle(show_chrome=False)
    with_chrome = LessonRenderer(BOARD)
    without = LessonRenderer(BOARD, style=style)
    footer = (slice(650, 700), slice(1000, 1280))
    assert not np.array_equal(
        with_chrome.render(one_page())[footer], with_chrome._background[footer]
    )  # "1 / 1" drawn
    assert np.array_equal(
        without.render(one_page())[footer], without._background[footer]
    )  # nothing drawn
    picture(tmp_path / "a.png", size=(72, 128))
    image = LessonRenderer(BOARD, assets_dir=tmp_path, style=style).render(
        one_page("image", "a.png")
    )
    assert tuple(image[10, 1200]) == (0, 0, 255)  # no dark title bar over the picture


# ---- draw pages ---------------------------------------------------------------------
def test_draw_page_has_an_empty_area_on_the_right_and_text_on_the_left():
    r = LessonRenderer(BOARD)
    frame = r.render(one_page("draw", "Trace un triangle."))
    a = r.draw_area
    assert a.x > 400 and a.x + a.w <= 1280 and a.y + a.h <= 720
    assert tuple(frame[a.y + a.h // 2 + 3, a.x + a.w // 2 + 3]) == (
        255,
        255,
        255,
    )  # empty area color
    assert frame[200:260, 90:420].min() < 150  # dark instruction text on the left


# ---- image pages --------------------------------------------------------------------
def test_image_page_shows_the_picture_with_a_title_bar(tmp_path):
    picture(tmp_path / "pic.png", size=(72, 128))
    lesson = one_page("image", "pic.png", "Mon image")
    frame = LessonRenderer(BOARD, assets_dir=tmp_path).render(lesson)
    assert frame.shape == (720, 1280, 3)
    assert tuple(frame[400, 640]) == (0, 0, 255)  # the picture (red) fills the board
    assert frame[10, 1200].tolist() != [0, 0, 255]  # the title bar darkens the top


def test_image_path_can_be_absolute(tmp_path):
    picture(tmp_path / "abs.png")
    lesson = one_page("image", str(tmp_path / "abs.png"))
    frame = LessonRenderer(BOARD, assets_dir="/does/not/exist").render(lesson)
    assert tuple(frame[360, 640]) == (0, 0, 255)


def test_missing_image_shows_a_message_instead_of_crashing(tmp_path):
    frame = LessonRenderer(BOARD, assets_dir=tmp_path).render(
        one_page("image", "nope.png")
    )
    assert frame.shape == (720, 1280, 3)
    assert (
        has_color(frame, STYLE.color_error) or (frame[:, :, 2] > frame[:, :, 0]).any()
    )


def test_zoom_on_a_lesson_image_survives_redraws_and_resets_on_a_new_image(tmp_path):
    picture(tmp_path / "a.png")
    picture(tmp_path / "b.png", color=(255, 0, 0))
    lesson = Lesson(
        [LessonPage("A", "image", "a.png"), LessonPage("B", "image", "b.png")]
    )
    r = LessonRenderer(BOARD, assets_dir=tmp_path)
    r.render(lesson)
    r.viewer.zoom_in((640.0, 360.0))
    r.render(lesson)  # same page drawn again: the zoom is kept
    assert r.viewer.zoom == pytest.approx(1.5)
    lesson.next()
    r.render(lesson)  # another image: starts at the fitted view
    assert r.viewer.zoom == 1.0


def test_title_bar_is_drawn_on_a_copy_not_on_the_viewer_cache(tmp_path):
    picture(tmp_path / "a.png", size=(72, 128))  # same ratio as the board: no bars
    r = LessonRenderer(BOARD, assets_dir=tmp_path)
    lesson = one_page("image", "a.png")
    frame = r.render(lesson)
    assert tuple(r.viewer.render()[10, 1200]) == (
        0,
        0,
        255,
    )  # the viewer's own frame is untouched
    assert tuple(frame[10, 1200]) != (
        0,
        0,
        255,
    )  # the returned frame has the dark title bar
