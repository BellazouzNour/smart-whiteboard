"""Tests for the shapes (rectangle, ellipse, triangle, line, arrow) and for shapes / text as draggable objects."""

import numpy as np
import pytest

from whiteboard.common.types import Rect
from whiteboard.content import SHAPE_KINDS, DraggableObject, ObjectLayer, draw_shape

BLUE = (235, 150, 60)
RECT = Rect(40, 30, 120, 80)


def blank():
    return np.full((200, 240, 3), 255, np.uint8)


def painted(frame):
    return np.any(frame != 255, axis=2)


@pytest.mark.parametrize("kind", SHAPE_KINDS)
def test_every_shape_draws_something_inside_its_box_area(kind):
    frame = blank()
    draw_shape(frame, kind, RECT, BLUE, 6)
    ys, xs = np.nonzero(painted(frame))
    assert len(xs) > 50
    assert xs.min() >= RECT.x - 20 and xs.max() <= RECT.x + RECT.w + 20  # only near its box (arrow head, line cap)
    assert ys.min() >= RECT.y - 20 and ys.max() <= RECT.y + RECT.h + 20


def test_unknown_shape_and_offscreen_shape():
    with pytest.raises(ValueError):
        draw_shape(blank(), "star", RECT, BLUE)
    frame = blank()
    draw_shape(frame, "rect", Rect(1000, 1000, 50, 50), BLUE)  # outside: clipped, nothing happens
    assert not painted(frame).any()
    draw_shape(frame, "ellipse", Rect(200, 150, 100, 100), BLUE, 4, True)  # partly outside: no error
    assert painted(frame).any()


def test_rectangle_outline_vs_filled():
    outline, solid = blank(), blank()
    draw_shape(outline, "rect", RECT, BLUE, 6)
    draw_shape(solid, "rect", RECT, BLUE, 6, filled=True)
    cx, cy = RECT.x + RECT.w // 2, RECT.y + RECT.h // 2
    assert tuple(outline[cy, cx]) == (255, 255, 255)  # hollow
    assert tuple(solid[cy, cx]) == BLUE  # solid
    assert tuple(outline[cy, RECT.x + 2]) == BLUE  # the border is there in both
    assert painted(solid).sum() > painted(outline).sum()


def test_ellipse_is_round_not_a_rectangle():
    frame = blank()
    draw_shape(frame, "ellipse", RECT, BLUE, 4, filled=True)
    assert tuple(frame[RECT.y + RECT.h // 2, RECT.x + RECT.w // 2]) == BLUE
    assert tuple(frame[RECT.y + 2, RECT.x + 2]) == (255, 255, 255)  # the corner of the box stays empty


def test_triangle_apex_up_base_down():
    frame = blank()
    draw_shape(frame, "triangle", RECT, BLUE, 4, filled=True)
    top, base = RECT.y + 12, RECT.y + RECT.h - 6
    row_top = np.nonzero(painted(frame)[top])[0]
    row_base = np.nonzero(painted(frame)[base])[0]
    assert row_top.size < row_base.size  # narrow at the top, wide at the bottom


def test_line_direction_and_arrow_head():
    down, up = blank(), blank()
    draw_shape(down, "line", RECT, (0, 0, 0), 4, line_from=(0, 0))  # top-left to bottom-right
    draw_shape(up, "line", RECT, (0, 0, 0), 4, line_from=(0, 1))  # bottom-left to top-right
    assert painted(down)[RECT.y + 2, RECT.x + 2] and not painted(down)[RECT.y + RECT.h - 2, RECT.x + 2]
    assert painted(up)[RECT.y + RECT.h - 2, RECT.x + 2] and not painted(up)[RECT.y + 2, RECT.x + 2]
    line, arrow = blank(), blank()
    draw_shape(line, "line", RECT, (0, 0, 0), 4)
    draw_shape(arrow, "arrow", RECT, (0, 0, 0), 4)
    assert painted(arrow).sum() > painted(line).sum()  # the head adds pixels at the end


def test_antialiasing_gives_intermediate_values():
    frame = blank()
    draw_shape(frame, "ellipse", RECT, (0, 0, 0), 6)
    values = np.unique(frame[..., 0])
    assert len(values) > 4  # not only black and white


# --------------------------------------------------------------------------- as objects
def shape_obj(kind, **kw):
    return DraggableObject("s", RECT, kind=kind, color=BLUE, **kw)


def test_pick_follows_the_real_shape():
    ellipse = shape_obj("ellipse")
    assert ellipse.contains(ellipse.center) and not ellipse.contains((RECT.x + 3, RECT.y + 3))  # box corner
    triangle = shape_obj("triangle")
    assert triangle.contains((RECT.x + RECT.w // 2, RECT.y + RECT.h - 5))
    assert not triangle.contains((RECT.x + 3, RECT.y + 4))  # empty top-left corner
    line = shape_obj("line")  # top-left to bottom-right
    assert line.contains((RECT.x + RECT.w // 2, RECT.y + RECT.h // 2))
    assert not line.contains((RECT.x + RECT.w - 5, RECT.y + 5))  # the other corner is far from the line
    assert shape_obj("rect").contains((RECT.x + 3, RECT.y + 3))


def test_unknown_kind_is_refused():
    with pytest.raises(ValueError):
        DraggableObject("x", RECT, kind="hexagon")


def test_text_box_grows_with_its_text_and_keeps_its_corner():
    box = DraggableObject("t", Rect(50, 60, 10, 10), kind="text", color=BLUE, width=8)
    empty = box.rect
    assert empty.w >= 70 and empty.h >= 40  # an empty box is still easy to see and to pick
    box.set_text("Bonjour tout le monde")
    assert box.rect.x == 50 and box.rect.y == 60 and box.rect.w > empty.w
    box.set_text("é")
    assert box.rect.w == empty.w or box.rect.w < 200


def test_layer_add_remove_delete_selected_and_new_ids():
    layer = ObjectLayer([], bounds=Rect(0, 0, 240, 200))
    a = layer.add(shape_obj("rect"))
    ids = {layer.new_id("rect") for _ in range(3)}
    assert len(ids) == 3 and "s" not in ids
    with pytest.raises(ValueError):
        layer.add(shape_obj("ellipse"))  # same id
    assert layer.selected is a
    assert layer.delete_selected() is True and layer.objects == [] and layer.selected is None
    assert layer.delete_selected() is False


def test_removing_the_held_object_drops_it_and_clear_empties_everything():
    layer = ObjectLayer([])
    o = layer.add(shape_obj("rect"))
    layer.click((RECT.x + 5, RECT.y + 5))
    assert layer.holding
    layer.remove(o)
    assert not layer.holding and layer.objects == []
    layer.add(DraggableObject("x", RECT, kind="text", text="hi"))
    layer.clear()
    assert layer.objects == [] and layer.selected is None


def test_reset_removes_added_objects_but_restores_the_first_ones():
    first = DraggableObject("first", Rect(10, 10, 40, 30))
    layer = ObjectLayer([first])
    first.move_to((100, 100))
    layer.add(shape_obj("rect"))
    layer.reset()
    assert layer.objects == [first] and first.rect == Rect(10, 10, 40, 30)


def test_render_shapes_text_and_selection_frame():
    layer = ObjectLayer([])
    layer.add(shape_obj("ellipse", filled=True))
    text = layer.add(DraggableObject("t", Rect(20, 150, 10, 10), kind="text", text="Hello", color=(0, 0, 0)))
    layer.editing = text
    frame = blank()
    layer.render(frame)
    assert painted(frame)[RECT.y + RECT.h // 2, RECT.x + RECT.w // 2]  # the ellipse
    assert painted(frame)[text.rect.y : text.rect.y + text.rect.h, text.rect.x : text.rect.x + text.rect.w].any()
