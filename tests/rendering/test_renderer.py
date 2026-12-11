"""Tests for Renderer.compose and draw_pointer (no window is opened)."""

import numpy as np
import pytest

from whiteboard.common.types import BoardSpec, PointerSample
from whiteboard.rendering import RenderConfig, Renderer, Scene, draw_pointer

BOARD = BoardSpec(320, 180)
CFG = RenderConfig(
    background=(20, 20, 20), pointer_radius=6, pointer_color=(0, 255, 255)
)


def sample(xy, visible=True):
    return PointerSample(
        timestamp=0.0, visible=visible, image_xy=None, board_xy=xy, confidence=1.0
    )


def test_compose_size_equals_board_and_background():
    frame = Renderer(BOARD, CFG).compose(Scene(), None)
    assert frame.shape == (180, 320, 3) and frame.dtype == np.uint8
    assert (frame == 20).all()


def test_layers_are_drawn_bottom_to_top():
    low = np.full((180, 320, 3), 50, dtype=np.uint8)
    high = np.full((180, 320, 3), 99, dtype=np.uint8)
    frame = Renderer(BOARD, CFG).compose(Scene(layers=[low, high]), None)
    assert (frame == 99).all()


def test_wrong_size_layer_is_clipped_not_fatal():
    small = np.full((10, 10, 3), 200, dtype=np.uint8)
    frame = Renderer(BOARD, CFG).compose(Scene(layers=[small]), None)
    assert (frame[:10, :10] == 200).all() and (frame[10:, :] == 20).all()


def test_overlays_run_in_order_before_pointer():
    def red(f):
        f[:] = (0, 0, 255)

    pointer = sample((100.0, 90.0))
    frame = Renderer(BOARD, CFG).compose(Scene(overlays=[red]), pointer)
    assert tuple(frame[0, 0]) == (0, 0, 255)  # overlay applied
    assert tuple(frame[90, 100]) == (0, 255, 255)  # pointer on top of overlay


def test_visible_pointer_is_a_filled_disk():
    frame = Renderer(BOARD, CFG).compose(Scene(), sample((100.0, 90.0)))
    assert tuple(frame[90, 100]) == (0, 255, 255)


def test_lost_pointer_is_a_hollow_dim_ring():
    frame = Renderer(BOARD, CFG).compose(Scene(), sample((100.0, 90.0), visible=False))
    assert tuple(frame[90, 100]) == (20, 20, 20)  # center not filled
    ring = frame[90, 106]
    assert tuple(ring) != (20, 20, 20) and ring.max() < 255  # dim, not the bright color


def test_pointer_none_or_never_seen_draws_nothing():
    r = Renderer(BOARD, CFG)
    assert (r.compose(Scene(), None) == 20).all()
    assert (r.compose(Scene(), sample(None, visible=False)) == 20).all()


def test_pointer_at_border_or_outside_does_not_crash():
    r = Renderer(BOARD, CFG)
    r.compose(Scene(), sample((0.0, 0.0)))
    r.compose(Scene(), sample((319.0, 179.0)))
    assert (r.compose(Scene(), sample((-500.0, 900.0))) == 20).all()


def test_pointer_coordinates_are_rounded_to_pixels():
    f = np.zeros((50, 50, 3), dtype=np.uint8)
    draw_pointer(f, (24.6, 24.4), True, RenderConfig(pointer_radius=3))
    assert tuple(f[24, 25]) == (40, 40, 220)


def test_debug_overlay_off_by_default_and_on_when_asked():
    off = Renderer(BOARD, CFG).compose(Scene(), None)
    on = Renderer(BOARD, RenderConfig(show_debug=True)).compose(Scene(), None)
    assert (off == 20).all()
    assert (on != off).any()


def test_show_rejects_wrong_frame_shape_without_opening_a_window():
    with pytest.raises(ValueError):
        Renderer(BOARD, CFG).show(np.zeros((10, 10, 3), dtype=np.uint8))


def test_close_without_window_is_safe():
    r = Renderer(BOARD, CFG)
    r.close()
    r.close()
    assert r.mouse_position is None
