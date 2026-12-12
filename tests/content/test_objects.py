"""Tests for DraggableObject and ObjectLayer: pick on a click, follow the pointer, drop on the next click."""

import numpy as np
import pytest

from whiteboard.common.types import Rect
from whiteboard.content import DraggableObject, ObjectLayer


def box(id_="a", x=100, y=100, w=80, h=60):
    return DraggableObject(id_, Rect(x, y, w, h), label=id_)


def test_contains_and_move_to_center():
    o = box()
    assert o.contains((100, 100)) and o.contains((179, 159))
    assert not o.contains((180, 100)) and not o.contains((99, 100))  # right / left edge rule of Rect
    o.move_to((500, 400))
    assert o.center == (500, 400) and (o.rect.w, o.rect.h) == (80, 60)


def test_invalid_object_and_duplicate_ids():
    with pytest.raises(ValueError):
        DraggableObject("x", Rect(0, 0, 0, 10))
    with pytest.raises(ValueError):
        ObjectLayer([box("a"), box("a")])


def test_pick_returns_topmost_and_does_not_change_anything():
    below, above = box("below"), box("above", x=120, y=120)
    layer = ObjectLayer([below, above])
    assert layer.pick((130, 130)) is above  # overlap: the last one is on top
    assert layer.pick((105, 105)) is below
    assert layer.pick((900, 900)) is None
    assert not layer.holding


def test_click_picks_then_drops_and_object_follows():
    o = box()
    layer = ObjectLayer([o])
    assert layer.click((110, 110)) is True and layer.held is o
    layer.follow((400, 300))
    assert o.rect == Rect(390, 290, 80, 60)  # grabbed at (+10, +10) from the corner: no jump
    assert layer.click((400, 300)) is True and not layer.holding  # the next click drops it
    layer.follow((700, 700))  # nothing is held any more
    assert o.rect == Rect(390, 290, 80, 60)


def test_no_jump_at_pick():
    o = box()
    layer = ObjectLayer([o])
    layer.click((170, 150))  # near the bottom-right corner
    before = o.rect
    layer.follow((170, 150))
    assert o.rect == before


def test_click_on_nothing_is_not_used():
    layer = ObjectLayer([box()])
    assert layer.click((900, 900)) is False and not layer.holding


def test_picked_object_goes_on_top():
    a, b = box("a"), box("b")
    layer = ObjectLayer([a, b])
    layer.click((110, 110))  # b is on top, so b is picked
    assert layer.held is b
    layer.drop()
    assert layer.pick((110, 110)) is b
    other = ObjectLayer([box("a", x=100), box("b", x=300)])
    other.click((110, 110))
    other.drop()
    assert other.objects[-1].id == "a"  # the picked one is now the last (top) one


def test_drop_anywhere_even_on_another_object():
    a, b = box("a"), box("b", x=400, y=400)
    layer = ObjectLayer([a, b])
    layer.click((110, 110))
    assert layer.click((410, 410)) is True  # drop: not a pick of b
    assert not layer.holding and layer.held is None


def test_bounds_keep_object_inside():
    o = box()
    area = Rect(50, 50, 600, 400)
    layer = ObjectLayer([o], bounds=area)
    layer.click((110, 110))
    layer.follow((5000, 5000))
    assert o.rect.x + o.rect.w == 650 and o.rect.y + o.rect.h == 450
    layer.follow((-5000, -5000))
    assert (o.rect.x, o.rect.y) == (50, 50)


def test_reset_restores_positions_and_releases():
    o = box()
    layer = ObjectLayer([o])
    layer.click((110, 110))
    layer.follow((600, 500))
    layer.reset()
    assert o.rect == Rect(100, 100, 80, 60) and not layer.holding


def test_render_draws_in_place_and_clips():
    frame = np.full((300, 400, 3), 255, np.uint8)
    layer = ObjectLayer([box("a", x=50, y=50), box("b", x=380, y=280)])  # the second one leaves the frame
    layer.render(frame)
    assert not np.all(frame == 255)
    assert tuple(frame[80, 90]) != (255, 255, 255)  # inside the first box
    layer.click((60, 60))
    before = frame.copy()
    layer.render(frame)  # the held one is drawn differently (shadow, thick outline)
    assert not np.array_equal(before, frame)
