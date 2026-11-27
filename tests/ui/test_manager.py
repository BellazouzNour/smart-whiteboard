"""Tests for UIManager (menu + always-on toolbar) and the default menu structure."""

import numpy as np

from whiteboard.common.types import BoardSpec, ClickEvent, ClickKind, PointerSample
from whiteboard.ui import UIManager, default_menu_items

BOARD = BoardSpec(1280, 720)

# The action vocabulary documented in docs/subsystems/08_ui.md (app and content rely on it).
KNOWN_ACTIONS = {
    "goto:draw", "goto:image", "goto:lesson",
    "pen:white", "pen:red", "pen:blue", "pen:thin", "pen:thick", "draw:clear",
    "zoom:in", "zoom:out", "zoom:reset",
    "menu:home", "app:reset",
}  # fmt: skip


def left(xy):
    return ClickEvent(ClickKind.LEFT, xy, 0.0)


def center(rect):
    return (rect.x + rect.w / 2, rect.y + rect.h / 2)


def test_click_on_menu_item_returns_its_action():
    ui = UIManager(BOARD)
    ui.handle_click(left(center(ui.menu.layout()["draw"])))  # open Draw
    r = ui.menu.layout()["pen_red"]
    assert ui.handle_click(left(center(r))) == ["pen:red"]


def test_click_on_nothing_returns_empty_list():
    assert UIManager(BOARD).handle_click(left((5.0, 400.0))) == []


def test_right_click_goes_back_and_returns_nothing():
    ui = UIManager(BOARD)
    ui.handle_click(left(center(ui.menu.layout()["draw"])))
    assert ui.handle_click(ClickEvent(ClickKind.RIGHT, (640.0, 300.0), 0.0)) == []
    assert ui.menu.title() == "Main menu"


def test_home_and_reset_buttons_work_from_a_submenu():
    ui = UIManager(BOARD)
    for name, action in (("home", "menu:home"), ("reset", "app:reset")):
        ui.handle_click(left(center(ui.menu.layout()["draw"])))  # go into a submenu
        assert ui.menu.title() == "Draw"
        rect = ui._toolbar[name][0]
        assert ui.handle_click(left(center(rect))) == [action]
        assert ui.menu.title() == "Main menu"  # menu was reset


def test_toolbar_works_even_when_menu_is_hidden_but_items_do_not():
    ui = UIManager(BOARD)
    ui.menu_visible = False
    assert ui.handle_click(left(center(ui.menu.layout()["lesson"]))) == []
    assert ui.handle_click(left(center(ui._toolbar["home"][0]))) == ["menu:home"]


def test_right_click_on_toolbar_does_not_trigger_it():
    ui = UIManager(BOARD)
    xy = center(ui._toolbar["reset"][0])
    assert ui.handle_click(ClickEvent(ClickKind.RIGHT, xy, 0.0)) == []


def test_draw_with_every_kind_of_pointer_does_not_crash():
    ui = UIManager(BOARD)
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    ui.draw(frame, None)
    ui.draw(frame, PointerSample(0.0, False, None, (10.0, 10.0), 0.0))
    ui.draw(frame, PointerSample(0.0, True, None, None, 0.0))
    ui.draw(frame, PointerSample(0.0, True, None, (-50.0, 9000.0), 1.0))
    assert frame.any()


def test_toolbar_hover_changes_its_color_and_clears_when_hand_is_lost():
    ui = UIManager(BOARD)
    rect = ui._toolbar["home"][0]
    probe = (rect.y + rect.h // 2, rect.x + 14)
    a = np.zeros((720, 1280, 3), dtype=np.uint8)
    ui.draw(a, PointerSample(0.0, True, None, center(rect), 1.0))
    b = np.zeros((720, 1280, 3), dtype=np.uint8)
    ui.draw(b, PointerSample(0.0, False, None, center(rect), 0.0))
    assert tuple(a[probe]) != tuple(b[probe])


def test_toolbar_fits_in_small_boards():
    ui = UIManager(BoardSpec(640, 480))
    for rect, _, _ in ui._toolbar.values():
        assert 0 <= rect.x and rect.x + rect.w <= 640


# ---- default menu structure ---------------------------------------------------
def walk(items):
    for it in items:
        yield it
        yield from walk(it.children)


def test_default_menu_has_a_submenu_level_and_clean_structure():
    items = default_menu_items()
    all_items = list(walk(items))
    ids = [i.id for i in all_items]
    assert len(ids) == len(set(ids))  # unique ids
    assert any(i.children for i in items)  # requirement: >= 1 submenu level
    for i in all_items:
        assert (i.action is None) == bool(
            i.children
        )  # parents have no action, leaves do
    actions = {i.action for i in all_items if i.action}
    assert actions <= KNOWN_ACTIONS  # nothing undocumented
