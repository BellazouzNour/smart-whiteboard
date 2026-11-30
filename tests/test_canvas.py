import numpy as np

from whiteboard.drawing import PEN_PRESETS, THICKNESS_PRESETS, Canvas, Pen

PEN = Pen((0, 0, 255), 3)


def painted(img):
    return np.any(img != 0, axis=2)


def test_new_canvas_is_blank_with_right_shape_and_dtype():
    img = Canvas(80, 50).render()
    assert img.shape == (50, 80, 3) and img.dtype == np.uint8
    assert painted(img).sum() == 0


def test_background_colour_is_used():
    img = Canvas(10, 10, background=(5, 6, 7)).render()
    assert (img == (5, 6, 7)).all()


def test_stroke_draws_pixels_and_is_drawing_flag():
    c = Canvas(80, 50)
    assert not c.is_drawing
    c.begin_stroke(PEN, (10, 10))
    assert c.is_drawing
    c.add_point((40, 10))
    c.end_stroke()
    assert not c.is_drawing
    mask = painted(c.render())
    assert mask[10, 10] and mask[10, 40]


def test_single_click_leaves_a_dot():
    c = Canvas(80, 50)
    c.begin_stroke(PEN, (20, 20))
    c.end_stroke()
    assert painted(c.render())[20, 20]


def test_fast_movement_leaves_no_gap():
    c = Canvas(200, 50)
    c.begin_stroke(PEN, (5, 25))
    c.add_point((190, 25))                 # one huge jump between two samples
    mask = painted(c.render())
    assert mask[25, 5:191].all()


def test_add_point_without_begin_is_ignored():
    c = Canvas(80, 50)
    c.add_point((10, 10))
    assert painted(c.render()).sum() == 0


def test_clear_empties_canvas():
    c = Canvas(80, 50)
    c.begin_stroke(PEN, (10, 10)); c.add_point((30, 30)); c.end_stroke()
    c.clear()
    assert painted(c.render()).sum() == 0 and not c.is_drawing


def test_undo_removes_only_the_last_stroke():
    c = Canvas(80, 50)
    c.begin_stroke(PEN, (10, 10)); c.add_point((30, 10)); c.end_stroke()
    c.begin_stroke(PEN, (10, 40)); c.add_point((30, 40)); c.end_stroke()
    c.undo()
    mask = painted(c.render())
    assert mask[10, 20] and not mask[40, 20]


def test_undo_while_drawing_cancels_the_current_stroke():
    c = Canvas(80, 50)
    c.begin_stroke(PEN, (10, 10)); c.add_point((30, 10)); c.end_stroke()
    c.begin_stroke(PEN, (10, 40)); c.add_point((30, 40))
    c.undo()
    assert not c.is_drawing
    mask = painted(c.render())
    assert mask[10, 20] and not mask[40, 20]


def test_undo_on_empty_canvas_does_nothing():
    c = Canvas(80, 50)
    c.undo()
    assert painted(c.render()).sum() == 0


def test_begin_stroke_while_drawing_finishes_the_previous_one():
    c = Canvas(80, 50)
    c.begin_stroke(PEN, (10, 10)); c.add_point((30, 10))
    c.begin_stroke(PEN, (10, 40))
    c.undo()                                # removes the second stroke only (it is in progress)
    assert painted(c.render())[10, 20]


def test_render_returns_a_copy():
    c = Canvas(80, 50)
    img = c.render()
    img[:] = 255
    assert painted(c.render()).sum() == 0


def test_presets_offer_at_least_two_colours_and_two_thicknesses():
    assert len(PEN_PRESETS) >= 2 and len({p.color_bgr for p in PEN_PRESETS.values()}) >= 2
    assert len(set(THICKNESS_PRESETS.values())) >= 2