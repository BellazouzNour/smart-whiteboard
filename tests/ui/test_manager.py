"""Tests for the desktop-style interface: screens, controls, actions, selection, drawing."""

import numpy as np
import pytest

from whiteboard.common.drawing import text_size
from whiteboard.common.types import (
    BoardSpec,
    ClickEvent,
    ClickKind,
    PointerSample,
    Rect,
)
from whiteboard.ui import (
    SCREENS,
    DesktopIcon,
    DocumentCard,
    LayoutCtx,
    Theme,
    UIManager,
    default_icons,
    default_menu_items,
    settings_menu_items,
)
from whiteboard.ui.icons import draw_icon
from whiteboard.ui.widgets import draw_pill, draw_stroke, draw_swatch, fit_text

BOARD = BoardSpec(1280, 720)

# The action vocabulary documented in docs/subsystems/08_ui.md (app, drawing and content rely on it).
KNOWN_ACTIONS = {
    "goto:draw", "goto:image", "goto:lesson", "goto:documents", "goto:settings", "documents:import",
    "documents:page_previous", "documents:page_next",
    "lesson:open:0", "lesson:open:1", "lesson:open:2", "lesson:open:3", "lesson:open:4",
    "lesson:open:5", "lesson:open:6", "lesson:open:7", "lesson:open:8", "lesson:open:9",
    "lesson:open:10", "lesson:open:11",
    "pen:white", "pen:red", "pen:blue", "pen:green", "pen:yellow", "pen:orange",
    "pen:thin", "pen:medium", "pen:thick", "pen:toggle", "draw:undo", "draw:clear", "draw:delete",
    "tool:pen", "tool:rect", "tool:ellipse", "tool:triangle", "tool:line", "tool:arrow", "tool:text", "tool:fill",
    "zoom:in", "zoom:out", "zoom:reset", "image:select:0", "image:select:1", "image:select:2",
    "image:select:3", "image:select:4", "lesson:previous", "lesson:next", "menu:home", "app:reset",
    "setting:pointer:small", "setting:pointer:medium", "setting:pointer:large",
    "setting:zoom:slow", "setting:zoom:normal", "setting:zoom:fast",
}  # fmt: skip


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def make(board=BOARD, **kwargs):
    return UIManager(board, **kwargs)


def find(ui, control_id):
    return next(c for c in ui.controls_for(ui.screen) if c.id == control_id)


def center(rect):
    return (rect.x + rect.w / 2, rect.y + rect.h / 2)


def click(ui, control_id, kind=ClickKind.LEFT):
    return ui.handle_click(ClickEvent(kind, center(find(ui, control_id).rect), 0.0))


def at(ui, xy, kind=ClickKind.LEFT):
    return ui.handle_click(ClickEvent(kind, xy, 0.0))


def pointer(xy, visible=True):
    return PointerSample(0.0, visible, None, xy, 1.0)


def blank(board=BOARD):
    return np.zeros((board.height, board.width, 3), dtype=np.uint8)


def overlap(a: Rect, b: Rect) -> bool:
    return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h


def with_thumbs(ui, n=3):
    w, h = ui.thumbnail_size
    ui.set_thumbnails(
        [np.full((h, w, 3), 40 * (i % 6 + 1), dtype=np.uint8) for i in range(n)]
    )


# ---- the desktop --------------------------------------------------------------
def test_starts_on_the_desktop():
    ui = make()
    assert ui.screen == "desktop" and ui.menu_visible


@pytest.mark.parametrize(
    ("icon", "action", "screen"),
    [
        ("draw", "goto:draw", "draw"),
        ("images", "goto:image", "images"),
        ("lesson", "goto:lesson", "lesson"),
        ("settings", "goto:settings", "settings"),
        ("documents", "goto:documents", "documents"),
    ],
)
def test_clicking_an_icon_opens_its_window(icon, action, screen):
    ui = make()
    assert click(ui, icon) == [action]
    assert ui.screen == screen


def test_decorative_icon_does_nothing():
    ui = make()
    assert click(ui, "trash") == [] and ui.screen == "desktop"


def test_click_on_an_empty_part_of_the_desktop_does_nothing():
    ui = make()
    assert at(ui, (900.0, 200.0)) == [] and ui.screen == "desktop"


def test_default_icons_are_a_small_realistic_set():
    icons = default_icons()
    assert 4 <= len(icons) <= 8
    assert len({i.id for i in icons}) == len(icons)
    assert sum(1 for i in icons if i.action is None) >= 1  # some are only decoration


def test_custom_icons_can_be_given():
    ui = make(icons=[DesktopIcon("draw", "Draw", "goto:draw")])
    assert [c.id for c in ui.controls_for("desktop") if c.kind == "icon"] == ["draw"]


def test_right_click_on_the_desktop_does_nothing():
    ui = make()
    assert at(ui, (640.0, 300.0), ClickKind.RIGHT) == [] and ui.screen == "desktop"


# ---- Home and Reset -------------------------------------------------------------
@pytest.mark.parametrize(
    "screen", ["draw", "images", "lesson", "documents", "settings"]
)
def test_home_goes_back_to_the_desktop_from_every_window(screen):
    ui = make()
    ui.set_screen(screen)
    assert click(ui, "home") == ["menu:home"] and ui.screen == "desktop"


def test_home_and_reset_are_on_the_desktop_taskbar_too():
    ui = make()
    assert click(ui, "home") == ["menu:home"] and click(ui, "reset") == ["app:reset"]


def test_reset_restores_the_defaults():
    ui = make()
    click(ui, "draw")
    click(ui, "color_red")
    click(ui, "stroke_thick")
    assert click(ui, "reset") == ["app:reset"]
    assert (
        ui.screen == "desktop"
        and ui.selected["color"] == "blue"
        and ui.selected["stroke"] == "medium"
    )


# ---- Draw window ------------------------------------------------------------------
def test_draw_window_has_every_option_visible_at_once():
    ui = make()
    ui.set_screen("draw")
    ids = {c.id for c in ui.controls_for("draw")}
    assert {
        "color_white",
        "color_red",
        "color_blue",
        "stroke_thin",
        "stroke_medium",
        "stroke_thick",
        "undo",
        "clear",
    } <= ids


def test_choosing_a_color_and_a_thickness_returns_actions_and_remembers():
    ui = make()
    ui.set_screen("draw")
    assert click(ui, "color_red") == ["pen:red"] and ui.selected["color"] == "red"
    assert (
        click(ui, "stroke_thick") == ["pen:thick"] and ui.selected["stroke"] == "thick"
    )
    assert click(ui, "color_blue") == ["pen:blue"] and ui.selected["color"] == "blue"
    ui.set_screen("desktop")
    ui.set_screen("draw")
    assert ui.selected["color"] == "blue"  # the choice survives leaving the window


def test_undo_and_clear():
    ui = make()
    ui.set_screen("draw")
    assert click(ui, "undo") == ["draw:undo"] and click(ui, "clear") == ["draw:clear"]


def test_selected_color_has_a_ring_and_the_others_do_not():
    ui = make()
    ui.set_screen("draw")
    ring_offset = 24 + 9 - 2  # radius of a swatch + ring, measured on the ring itself

    def ring_pixel(color_id):
        cx, cy = center(find(ui, color_id).rect)
        frame = blank()
        ui.draw(frame, None)
        return tuple(int(v) for v in frame[int(cy), int(cx) + ring_offset])

    assert (
        max(abs(a - b) for a, b in zip(ring_pixel("color_blue"), Theme().accent)) < 16  # anti-aliased
        and ring_pixel("color_red") != Theme().accent
    )
    click(ui, "color_red")
    assert (
        max(abs(a - b) for a, b in zip(ring_pixel("color_red"), Theme().accent)) < 16  # anti-aliased
        and ring_pixel("color_white") != Theme().accent
    )


def test_draw_window_gives_a_large_canvas_area():
    ui = make()
    ui.set_screen("draw")
    area = ui.content_area
    assert area.w > 900 and area.h > 550 and area.x > 150


# ---- Images window ----------------------------------------------------------------
def test_images_window_zoom_buttons():
    ui = make()
    ui.set_screen("images")
    assert (
        click(ui, "zoom_in") == ["zoom:in"]
        and click(ui, "zoom_out") == ["zoom:out"]
        and click(ui, "zoom_reset") == ["zoom:reset"]
    )


def test_thumbnails_become_selectable_controls():
    ui = make()
    ui.set_screen("images")
    assert not any(c.kind == "thumb" for c in ui.controls_for("images"))
    with_thumbs(ui, 3)
    assert click(ui, "thumb_1") == ["image:select:1"] and ui.selected["image"] == "1"
    ui.select("image", 2)
    assert ui.selected["image"] == "2"


def test_thumbnails_are_limited_and_checked():
    ui = make()
    with_thumbs(ui, 9)
    assert sum(1 for c in ui.controls_for("images") if c.kind == "thumb") == 5
    with pytest.raises(ValueError):
        ui.set_thumbnails([np.zeros((10, 10), dtype=np.uint8)])


def test_thumbnail_pixels_are_drawn_in_their_slot():
    ui = make()
    ui.set_screen("images")
    with_thumbs(ui, 2)
    frame = blank()
    ui.draw(frame, None)
    r = find(ui, "thumb_1").rect
    assert tuple(frame[r.y + r.h // 2, r.x + r.w // 2]) == (80, 80, 80)


def test_zoom_out_is_disabled_at_the_fitted_view():
    ui = make()
    ui.set_screen("images")
    ui.set_zoom(1.0)
    assert click(ui, "zoom_out") == []
    ui.set_zoom(2.0)
    assert click(ui, "zoom_out") == ["zoom:out"]
    ui.set_zoom(None)  # unknown: do not block
    assert click(ui, "zoom_out") == ["zoom:out"]


# ---- Lesson window ----------------------------------------------------------------
def test_lesson_window_navigation_and_zoom():
    ui = make()
    ui.set_screen("lesson")
    ui.set_lesson_page(3, 9)
    assert click(ui, "previous") == ["lesson:previous"] and click(ui, "next") == [
        "lesson:next"
    ]
    assert click(ui, "zoom_in") == ["zoom:in"]


def test_previous_is_disabled_on_the_first_page_and_next_on_the_last():
    ui = make()
    ui.set_screen("lesson")
    ui.set_lesson_page(0, 9)
    assert click(ui, "previous") == [] and click(ui, "next") == ["lesson:next"]
    ui.set_lesson_page(8, 9)
    assert click(ui, "next") == [] and click(ui, "previous") == ["lesson:previous"]


def test_pen_button_is_hidden_until_the_drawing_is_ready():
    ui = make()
    ui.set_screen("lesson")
    assert "pen" not in {c.id for c in ui.controls_for("lesson")}
    ui = make(show_pen_button=True)
    ui.set_screen("lesson")
    assert click(ui, "pen") == ["pen:toggle"] and ui.selected["pen"] is True
    assert click(ui, "pen") == ["pen:toggle"] and ui.selected["pen"] is False


def test_page_number_and_zoom_readouts_are_drawn():
    ui = make()
    ui.set_screen("lesson")
    without = blank()
    ui.draw(without, None)
    ui.set_lesson_page(5, 9)
    with_page = blank()
    ui.draw(with_page, None)
    assert not np.array_equal(without, with_page)


def test_window_title_can_be_replaced():
    ui = make()
    ui.set_screen("lesson")
    default = blank()
    ui.draw(default, None)
    ui.set_window_title("Lesson - Le théorème de Pythagore")
    custom = blank()
    ui.draw(custom, None)
    assert not np.array_equal(default, custom)


def test_cached_backdrop_is_the_same_on_every_frame_and_follows_a_new_title():
    ui = make()
    for screen in ("draw", "settings"):
        ui.set_screen(screen)
        first, second = blank(), blank()
        ui.draw(first, None)
        ui.draw(second, None)
        assert np.array_equal(first, second)  # the cache changes nothing
        ui.set_window_title("Another title")
        renamed = blank()
        ui.draw(renamed, None)
        assert not np.array_equal(
            first, renamed
        )  # the cache was cleared by the new title
        ui.set_window_title(None)


# ---- Documents window (the lessons) ---------------------------------------------------------
def cards(n):
    return [DocumentCard(f"Lesson {i}", f"{i + 3} pages") for i in range(n)]


def test_documents_window_without_lessons_still_has_the_import_button():
    ui = make()
    ui.set_screen("documents")
    ids = {c.id for c in ui.controls_for("documents")}
    assert "import" in ids and not any(i.startswith("doc_") for i in ids)
    assert click(ui, "import") == ["documents:import"] and ui.screen == "documents"


def test_an_empty_library_shows_a_message_instead_of_cards():
    ui = make()
    ui.set_screen("documents")
    empty = blank()
    ui.draw(empty, None)
    ui.set_documents(cards(1))
    one = blank()
    ui.draw(one, None)
    area = ui.content_area
    cy, cx = area.y + area.h // 2, area.x + area.w // 2
    centre = (slice(cy - 20, cy + 20), slice(cx - 150, cx + 150))
    assert empty[centre].max() > 150  # "No lessons yet" is written in the middle
    assert one[centre].max() <= empty[centre].max()


def test_clicking_a_lesson_card_opens_that_lesson_in_the_lesson_window():
    ui = make()
    ui.set_documents(cards(3))
    click(ui, "documents")
    assert click(ui, "doc_1") == ["lesson:open:1"]
    assert ui.screen == "lesson" and ui.selected["document"] == "1"


def test_the_card_of_the_open_lesson_is_highlighted():
    ui = make()
    ui.set_documents(cards(3))
    ui.set_screen("documents")
    r = find(ui, "doc_2").rect
    probe = (r.y + r.h - 8, r.x + r.w - 20)
    before = blank()
    ui.draw(before, None)
    ui.select("document", 2)
    after = blank()
    ui.draw(after, None)
    assert tuple(before[probe]) != tuple(after[probe])


def test_nine_cards_per_page_and_paging_buttons_only_when_needed():
    ui = make()
    ui.set_documents(cards(9))
    ui.set_screen("documents")
    assert sum(c.kind == "card" for c in ui.controls_for("documents")) == 9
    assert not any(c.id.startswith("docs_") for c in ui.controls_for("documents"))
    ui.set_documents(cards(12))
    assert any(c.id == "docs_next" for c in ui.controls_for("documents"))


def test_paging_through_many_lessons_returns_no_action_and_stays_in_range():
    ui = make()
    ui.set_documents(cards(12))
    ui.set_screen("documents")
    assert click(ui, "docs_next") == [] and ui.documents_page == 1
    ids = [c.id for c in ui.controls_for("documents") if c.kind == "card"]
    assert ids == ["doc_9", "doc_10", "doc_11"]
    assert (
        click(ui, "docs_next") == [] and ui.documents_page == 1
    )  # already on the last page
    assert click(ui, "doc_10") == ["lesson:open:10"]
    ui.set_screen("documents")
    assert click(ui, "docs_previous") == [] and ui.documents_page == 0
    assert (
        click(ui, "docs_previous") == [] and ui.documents_page == 0
    )  # already on the first page


def test_a_shorter_list_brings_the_page_back_into_range_and_reset_goes_to_page_one():
    ui = make()
    ui.set_documents(cards(12))
    ui.set_screen("documents")
    click(ui, "docs_next")
    ui.set_documents(cards(4))
    assert ui.documents_page == 0
    ui.set_documents(cards(12))
    click(ui, "docs_next")
    ui.reset()
    assert ui.documents_page == 0 and ui.selected["document"] == "0"


def test_cards_with_very_long_or_empty_texts_draw_fine():
    ui = make()
    ui.set_documents(
        [
            DocumentCard("A" * 200, "B" * 200),
            DocumentCard("", ""),
            DocumentCard("Normal", "3 pages"),
        ]
    )
    ui.set_screen("documents")
    frame = blank()
    ui.draw(frame, pointer((200.0, 200.0)))
    assert frame.any()


def test_fit_text_shortens_with_dots_and_leaves_short_text_alone():
    assert fit_text("Short", 400, 1.0) == "Short"
    long = fit_text("A very long lesson title that cannot fit", 150, 1.0)
    assert long.endswith("...") and text_size(long, 1.0, 2)[0] <= 150 and len(long) < 40
    assert fit_text("", 50, 1.0) == ""


def test_the_desktop_has_no_title_text_in_the_wallpaper():
    ui = make()
    frame = blank()
    ui.draw(frame, None)
    middle = frame[330:390, 700:1220].astype(
        int
    )  # where the project name used to be written
    assert (
        np.abs(np.diff(middle, axis=1)).max() <= 3
    )  # only a smooth glow: letters would make sharp edges


def test_a_window_title_belongs_to_its_window():
    ui = make()
    ui.set_window_title("Le théorème de Pythagore", screen="lesson")
    ui.set_screen("draw")
    draw_default = blank()
    ui.draw(draw_default, None)
    ui.set_window_title(None, screen="lesson")  # nothing changed for the Draw window
    again = blank()
    ui.draw(again, None)
    assert np.array_equal(draw_default, again)
    ui.set_screen("lesson")
    plain = blank()
    ui.draw(plain, None)
    ui.set_window_title("Another", screen="lesson")
    renamed = blank()
    ui.draw(renamed, None)
    assert not np.array_equal(plain, renamed)
    with pytest.raises(ValueError):
        ui.set_window_title("x", screen="paint")


# ---- Settings (the submenu level) -----------------------------------------------------
def test_settings_has_submenus_with_choices():
    ui = make()
    click(ui, "settings")
    assert ui.menu.title() == "Options" and ui.menu.at_root
    assert at(ui, center(ui.menu.layout()["pointer"])) == []  # opens the submenu
    assert ui.menu.title() == "Pointer size"
    assert at(ui, center(ui.menu.layout()["pointer_large"])) == [
        "setting:pointer:large"
    ]


def test_right_click_goes_back_then_leaves_settings():
    ui = make()
    click(ui, "settings")
    at(ui, center(ui.menu.layout()["zoom_speed"]))
    assert (
        at(ui, (640.0, 300.0), ClickKind.RIGHT) == []
        and ui.menu.at_root
        and ui.screen == "settings"
    )
    assert (
        at(ui, (640.0, 300.0), ClickKind.RIGHT) == ["menu:home"]
        and ui.screen == "desktop"
    )


def test_home_resets_the_settings_menu():
    ui = make()
    click(ui, "settings")
    at(ui, center(ui.menu.layout()["pointer"]))
    click(ui, "home")
    assert ui.menu.at_root


def test_click_on_nothing_in_settings_does_nothing():
    ui = make()
    click(ui, "settings")
    assert at(ui, (5.0, 400.0)) == []


# ---- right click and hit margin -----------------------------------------------------------
@pytest.mark.parametrize("screen", ["draw", "images", "lesson"])
def test_right_click_in_an_application_window_is_left_to_the_application(screen):
    ui = make()
    ui.set_screen(screen)
    assert at(ui, (640.0, 300.0), ClickKind.RIGHT) == []


def test_hit_margin_helps_near_a_button_but_not_in_the_middle_of_a_gap():
    ui = make()
    ui.set_screen("draw")
    r = find(ui, "undo").rect
    cx = r.x + r.w / 2
    assert at(ui, (cx, r.y + r.h + 2)) == [
        "draw:undo"
    ]  # 2 px below the button: inside the margin
    assert (
        at(ui, (cx, r.y + r.h + 6)) == []
    )  # middle of the 12 px gap to the next button: nobody
    assert at(ui, center(find(ui, "clear").rect)) == [
        "draw:clear"
    ]  # exactly on another button: that one wins


def test_clicks_on_a_disabled_button_are_ignored():
    ui = make()
    ui.set_screen("lesson")
    ui.set_lesson_page(0, 3)
    assert click(ui, "previous") == []


def test_right_clicks_never_activate_buttons():
    ui = make()
    ui.set_screen("draw")
    assert click(ui, "clear", ClickKind.RIGHT) == []


# ---- layout ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "board",
    [
        BoardSpec(1280, 720),
        BoardSpec(640, 480),
        BoardSpec(1920, 1080),
        BoardSpec(800, 800),
    ],
)
def test_controls_fit_in_the_board_and_never_overlap(board):
    ui = make(board)
    with_thumbs(ui, 5)
    ui.show_pen_button = True
    for screen in SCREENS:
        controls = ui.controls_for(screen)
        assert len({c.id for c in controls}) == len(controls)  # unique ids
        for c in controls:
            r = c.rect
            assert (
                0 <= r.x
                and 0 <= r.y
                and r.x + r.w <= board.width
                and r.y + r.h <= board.height
            ), (screen, c.id)
        for i, a in enumerate(controls):
            for b in controls[i + 1 :]:
                assert not overlap(a.rect, b.rect), (screen, a.id, b.id)


@pytest.mark.parametrize(
    "board", [BoardSpec(1280, 720), BoardSpec(640, 480), BoardSpec(1920, 1080)]
)
def test_content_area_is_inside_the_board_and_free_of_controls(board):
    ui = make(board)
    with_thumbs(ui, 5)
    ui.show_pen_button = True
    for screen in SCREENS:
        ui.set_screen(screen)
        area = ui.content_area
        assert area.w > 0 and area.h > 0 and 0 <= area.x and 0 <= area.y
        assert area.x + area.w <= board.width and area.y + area.h <= board.height
        if screen != "desktop":  # on the desktop the icons are the content
            assert not any(overlap(area, c.rect) for c in ui.controls_for(screen)), (
                screen
            )


def test_layout_ctx_scales_and_anchors():
    full, half = LayoutCtx(BoardSpec(1280, 720)), LayoutCtx(BoardSpec(640, 360))
    assert full.rect_lt(10, 20, 30, 40) == Rect(10, 20, 30, 40)
    assert half.rect_lt(10, 20, 30, 40) == Rect(5, 10, 15, 20)
    r = half.rect_rb(1138, 672, 130, 40)  # anchored to the bottom right
    assert r.x + r.w == 640 - 6 and r.y + r.h == 360 - 4
    assert half.s == 0.5 and half.px(0.1) == 1  # a size is never zero


# ---- the action vocabulary -----------------------------------------------------------------
def test_every_action_is_documented():
    ui = make()
    with_thumbs(ui, 5)
    ui.show_pen_button = True
    actions = {
        c.action for screen in SCREENS for c in ui.controls_for(screen) if c.action
    }
    stack = list(settings_menu_items())
    while stack:
        item = stack.pop()
        stack.extend(item.children)
        if item.action:
            actions.add(item.action)
    assert actions <= KNOWN_ACTIONS, actions - KNOWN_ACTIONS


def test_legacy_menu_tree_is_still_available_and_clean():
    items = default_menu_items()
    stack = list(items)
    ids = []
    while stack:
        item = stack.pop()
        ids.append(item.id)
        stack.extend(item.children)
        assert (item.action is None) == bool(item.children)
    assert len(ids) == len(set(ids))


# ---- drawing -----------------------------------------------------------------------------
def test_every_screen_draws_with_every_kind_of_pointer():
    ui = make()
    with_thumbs(ui, 3)
    ui.show_pen_button = True
    ui.set_lesson_page(2, 9)
    ui.set_zoom(1.5)
    for screen in SCREENS:
        ui.set_screen(screen)
        frame = blank()
        for p in (
            None,
            pointer((10.0, 10.0), visible=False),
            PointerSample(0.0, True, None, None, 0.0),
            pointer((-50.0, 9000.0)),
            pointer((640.0, 360.0)),
        ):
            ui.draw(frame, p)
        assert frame.any(), screen


@pytest.mark.parametrize("board", [BoardSpec(640, 480), BoardSpec(1920, 1080)])
def test_every_screen_draws_on_other_board_sizes(board):
    ui = make(board)
    with_thumbs(ui, 3)
    ui.show_pen_button = True
    for screen in SCREENS:
        ui.set_screen(screen)
        frame = blank(board)
        ui.draw(frame, pointer((100.0, 100.0)))
        assert frame.any()


def test_the_desktop_covers_the_whole_frame_and_has_icons():
    ui = make()
    frame = blank()
    ui.draw(frame, None)
    assert (frame.max(axis=2) > 0).all()  # a wallpaper everywhere, no black hole
    r = find(ui, "draw").rect
    assert frame[r.y : r.y + r.h, r.x : r.x + r.w].max() > 200  # the icon is bright


def test_hovering_an_icon_highlights_it():
    ui = make()
    r = find(ui, "images").rect
    plain, hovered = blank(), blank()
    ui.draw(plain, None)
    ui.draw(hovered, pointer(center(r)))
    probe = (r.y + 3, r.x + 6)
    assert tuple(plain[probe]) != tuple(hovered[probe])


def test_hovering_a_button_changes_its_color_and_clears_when_the_hand_is_lost():
    ui = make()
    ui.set_screen("draw")
    r = find(ui, "undo").rect
    probe = (r.y + r.h // 2, r.x + 12)
    hovered, lost = blank(), blank()
    ui.draw(hovered, pointer(center(r)))
    ui.draw(lost, pointer(center(r), visible=False))
    assert tuple(hovered[probe]) != tuple(lost[probe])


def test_pressed_color_shows_then_fades():
    clock = FakeClock()
    ui = make(clock=clock)
    ui.set_screen("draw")
    r = find(ui, "undo").rect
    probe = (r.y + r.h // 2, r.x + 12)
    click(ui, "undo")
    pressed = blank()
    ui.draw(pressed, None)
    clock.t = Theme().press_seconds + 0.1
    later = blank()
    ui.draw(later, None)
    assert tuple(pressed[probe]) != tuple(later[probe])


def test_settings_screen_draws_the_menu():
    ui = make()
    click(ui, "settings")
    frame = blank()
    ui.draw(frame, None)
    b = ui.menu.layout()["pointer"]
    assert (
        frame[b.y + b.h // 2, b.x + 20].tolist() != frame[b.y - 30, b.x + 20].tolist()
    )


# ---- state and validation ---------------------------------------------------------------------
def test_set_screen_and_select_reject_unknown_names():
    ui = make()
    with pytest.raises(ValueError):
        ui.set_screen("paint")
    with pytest.raises(ValueError):
        ui.select("brush", "x")


def test_theme_validation():
    with pytest.raises(ValueError):
        Theme(radius=-1)
    with pytest.raises(ValueError):
        Theme(press_seconds=-0.5)


def test_icons_all_draw_something_and_unknown_icon_is_rejected():
    for name in ("draw", "images", "lesson", "settings", "documents", "trash"):
        frame = blank()
        draw_icon(frame, name, 200, 200, 1.0)
        assert frame.any(), name
    with pytest.raises(ValueError):
        draw_icon(blank(), "banana", 200, 200, 1.0)


def test_widgets_draw_in_every_state_without_crashing():
    theme, frame = Theme(), blank()
    rect = Rect(100, 100, 140, 46)
    for kwargs in (
        {},
        {"hover": True},
        {"pressed": True},
        {"selected": True},
        {"disabled": True},
    ):
        draw_pill(frame, rect, "Ok", theme, 1.0, **kwargs)
    draw_pill(frame, rect, "Next", theme, 1.0, arrow="right")
    draw_pill(frame, rect, "Previous", theme, 1.0, arrow="left")
    draw_swatch(frame, Rect(300, 100, 48, 48), (0, 0, 255), theme, 1.0, selected=True)
    draw_stroke(frame, rect, 14, theme, 1.0, hover=True)
    draw_pill(
        frame, Rect(-20, -20, 40, 30), "Edge", theme, 1.0
    )  # partly outside: clipped
    assert frame.any()


def test_draw_tools_strip_selects_one_tool_and_fill_is_a_switch():
    ui = make()
    ui.set_screen("draw")
    assert ui.selected["tool"] == "pen" and ui.selected["fill"] is False
    assert click(ui, "tool_ellipse") == ["tool:ellipse"]
    assert ui.selected["tool"] == "ellipse"
    assert click(ui, "fill") == ["tool:fill"] and ui.selected["fill"] is True
    assert click(ui, "fill") == ["tool:fill"] and ui.selected["fill"] is False
    assert click(ui, "delete") == ["draw:delete"]
    assert ui.selected["tool"] == "ellipse"  # the tool stays until another one is chosen
    ui.reset()
    assert ui.selected["tool"] == "pen"


def test_draw_canvas_is_below_the_tools_strip():
    ui = make()
    ui.set_screen("draw")
    area = ui.content_area
    for ctl in ui.controls_for("draw"):
        if ctl.id.startswith("tool_") or ctl.id in ("fill", "delete"):
            assert ctl.rect.y + ctl.rect.h <= area.y, ctl.id
