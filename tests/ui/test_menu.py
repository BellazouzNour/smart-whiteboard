"""Tests for Menu: layout, hit-testing, navigation, hover, pressed feedback, drawing."""

from itertools import pairwise

import numpy as np
import pytest

from whiteboard.common.types import ClickEvent, ClickKind, PointerSample, Rect
from whiteboard.ui import BACK_ID, Menu, MenuItem, MenuStyle, expand_rect

AREA = Rect(0, 80, 1280, 640)


def items():
    return [
        MenuItem(
            "draw",
            "Draw",
            children=[
                MenuItem("red", "Red", "pen:red"),
                MenuItem("blue", "Blue", "pen:blue"),
            ],
        ),
        MenuItem("lesson", "Lesson", "goto:lesson"),
    ]


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def click(menu, item_id, kind=ClickKind.LEFT):
    r = menu.layout()[item_id]
    return ClickEvent(kind, (r.x + r.w / 2, r.y + r.h / 2), 0.0)


def pointer(xy, visible=True):
    return PointerSample(0.0, visible, None, xy, 1.0)


# ---- layout -----------------------------------------------------------------
def test_layout_buttons_do_not_overlap_and_stay_in_area():
    rects = list(Menu(items(), AREA).layout().values())
    for a, b in pairwise(rects):
        assert a.y + a.h <= b.y  # one under the other, no overlap
    assert all(AREA.y <= r.y and r.y + r.h <= AREA.y + AREA.h for r in rects)


def test_layout_leaves_a_margin_under_the_last_button():
    menu = Menu([MenuItem(f"i{k}", "x", "x") for k in range(8)], AREA)
    last = list(menu.layout().values())[-1]
    assert last.y + last.h <= AREA.y + AREA.h - menu.style.bottom_margin


def test_layout_is_centered_horizontally():
    r = Menu(items(), AREA).layout()["draw"]
    assert r.x + r.w / 2 == AREA.x + AREA.w / 2


def test_layout_shrinks_when_many_items_but_not_below_minimum():
    many = [MenuItem(f"i{k}", f"Item {k}", "x") for k in range(10)]
    menu = Menu(many, AREA)
    heights = {r.h for r in menu.layout().values()}
    assert heights == {
        (AREA.h - menu.style.title_h - menu.style.bottom_margin - 9 * menu.style.gap)
        // 10
    }
    assert max(heights) < menu.style.item_h


def test_layout_absurd_number_of_items_uses_min_height_and_does_not_crash():
    many = [MenuItem(f"i{k}", "x", "x") for k in range(60)]
    menu = Menu(many, AREA)
    assert {r.h for r in menu.layout().values()} == {menu.style.min_item_h}
    menu.draw(np.zeros((720, 1280, 3), dtype=np.uint8))  # clipped, no crash


# ---- hit-testing ------------------------------------------------------------
def test_item_at_inside_margin_and_outside():
    menu = Menu(items(), AREA)
    r = menu.layout()["lesson"]
    m = menu.style.hit_margin
    assert menu.item_at((r.x + 10, r.y + 10)) == "lesson"
    assert (
        menu.item_at((r.x - m + 1, r.y + 10)) == "lesson"
    )  # just outside, inside the margin
    assert menu.item_at((r.x - m - 5, r.y + 10)) is None  # clearly outside
    assert menu.item_at((5, 5)) is None


def test_item_at_gap_between_two_buttons_is_nothing():
    menu = Menu(items(), AREA)
    a, b = menu.layout()["draw"], menu.layout()["lesson"]
    gap_middle = (a.y + a.h + b.y) / 2
    assert menu.item_at((a.x + 10, gap_middle)) is None


def test_expand_rect():
    assert expand_rect(Rect(10, 10, 20, 20), 3) == Rect(7, 7, 26, 26)


# ---- navigation and actions -------------------------------------------------
def test_left_click_on_leaf_returns_action():
    menu = Menu(items(), AREA)
    assert menu.handle_click(click(menu, "lesson")) == "goto:lesson"


def test_left_click_on_parent_opens_submenu_without_action():
    menu = Menu(items(), AREA)
    assert menu.handle_click(click(menu, "draw")) is None
    assert menu.title() == "Draw"
    assert set(menu.layout()) == {"red", "blue", BACK_ID}  # Back added automatically
    assert menu.handle_click(click(menu, "red")) == "pen:red"


def test_back_button_and_right_click_go_up_one_level():
    menu = Menu(items(), AREA)
    menu.handle_click(click(menu, "draw"))
    menu.handle_click(click(menu, BACK_ID))
    assert menu.title() == "Main menu"
    menu.handle_click(click(menu, "draw"))
    assert menu.handle_click(ClickEvent(ClickKind.RIGHT, (0.0, 0.0), 0.0)) is None
    assert menu.title() == "Main menu"


def test_right_click_on_main_menu_does_nothing():
    menu = Menu(items(), AREA)
    assert menu.handle_click(ClickEvent(ClickKind.RIGHT, (640.0, 300.0), 0.0)) is None
    assert menu.title() == "Main menu"


def test_click_on_nothing_returns_none():
    menu = Menu(items(), AREA)
    assert menu.handle_click(ClickEvent(ClickKind.LEFT, (5.0, 5.0), 0.0)) is None


def test_two_levels_of_submenus():
    deep = [
        MenuItem(
            "a",
            "A",
            children=[MenuItem("b", "B", children=[MenuItem("c", "C", "do:c")])],
        )
    ]
    menu = Menu(deep, AREA)
    menu.handle_click(click(menu, "a"))
    menu.handle_click(click(menu, "b"))
    assert menu.title() == "B"
    assert menu.handle_click(click(menu, "c")) == "do:c"
    menu.reset()
    assert menu.title() == "Main menu"


def test_reset_returns_to_main_menu():
    menu = Menu(items(), AREA)
    menu.handle_click(click(menu, "draw"))
    menu.reset()
    assert menu.title() == "Main menu"


# ---- hover ------------------------------------------------------------------
def test_hover_follows_pointer_and_clears_when_lost():
    menu = Menu(items(), AREA)
    r = menu.layout()["draw"]
    assert menu.hover(pointer((r.x + 5, r.y + 5))) == "draw"
    assert menu.hover(pointer((5.0, 5.0))) is None
    assert menu.hover(pointer((r.x + 5, r.y + 5), visible=False)) is None
    assert menu.hover(None) is None
    assert menu.hover(PointerSample(0.0, True, None, None, 0.0)) is None


# ---- pressed feedback and drawing ------------------------------------------
def test_pressed_color_shows_then_disappears_with_time():
    clock = FakeClock()
    menu = Menu(items(), AREA, clock=clock)
    r = menu.layout()["lesson"]
    probe = (r.y + r.h // 2, r.x + 20)  # a pixel inside the button, off the text
    menu.handle_click(click(menu, "lesson"))
    f1 = np.zeros((720, 1280, 3), dtype=np.uint8)
    menu.draw(f1)
    clock.t = menu.style.press_seconds + 0.1  # time passes
    f2 = np.zeros((720, 1280, 3), dtype=np.uint8)
    menu.draw(f2)
    assert tuple(f1[probe]) != tuple(f2[probe])  # green while pressed, grey after


def test_hover_changes_button_color():
    menu = Menu(items(), AREA)
    r = menu.layout()["lesson"]
    probe = (r.y + r.h // 2, r.x + 20)
    plain = np.zeros((720, 1280, 3), dtype=np.uint8)
    menu.draw(plain)
    menu.hover(pointer((r.x + 5, r.y + 5)))
    hovered = np.zeros((720, 1280, 3), dtype=np.uint8)
    menu.draw(hovered)
    assert tuple(plain[probe]) != tuple(hovered[probe])


def test_draw_writes_pixels_only_inside_the_frame_it_is_given():
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    Menu(items(), AREA).draw(frame)
    assert frame.any()
    assert not frame[: AREA.y, :].any()  # nothing above the menu area


# ---- construction errors ----------------------------------------------------
def test_empty_menu_rejected():
    with pytest.raises(ValueError):
        Menu([], AREA)


def test_duplicate_and_reserved_ids_rejected():
    with pytest.raises(ValueError):
        Menu([MenuItem("a", "A", "x"), MenuItem("a", "B", "y")], AREA)
    with pytest.raises(ValueError):
        Menu(
            [
                MenuItem("p", "P", children=[MenuItem("a", "A", "x")]),
                MenuItem("a", "A2", "x"),
            ],
            AREA,
        )
    with pytest.raises(ValueError):
        Menu([MenuItem(BACK_ID, "Hack", "x")], AREA)


def test_style_validation():
    with pytest.raises(ValueError):
        MenuStyle(hit_margin=6, gap=12)  # margins would overlap (6*2 >= 12)
    with pytest.raises(ValueError):
        MenuStyle(item_h=0)
    with pytest.raises(ValueError):
        MenuStyle(bottom_margin=-1)
    MenuStyle(hit_margin=0, gap=0)  # valid: no margin, no gap


# ---- root title and at_root (used by the Settings screen) ---------------------
def test_root_title_and_at_root():
    menu = Menu(items(), AREA, root_title="Options")
    assert menu.title() == "Options" and menu.at_root
    menu.handle_click(click(menu, "draw"))
    assert menu.title() == "Draw" and not menu.at_root
    menu.reset()
    assert menu.at_root
