"""Tests for draw_rounded_rect and vertical_gradient."""

import numpy as np
import pytest

from whiteboard.common.drawing import draw_rounded_rect, vertical_gradient

BG = 10
RED = (0, 0, 255)


def canvas(h=60, w=100):
    return np.full((h, w, 3), BG, dtype=np.uint8)


def test_fill_colors_the_center_but_not_the_rounded_corners():
    f = canvas()
    draw_rounded_rect(f, 10, 10, 80, 40, 15, fill=RED)
    assert tuple(f[30, 50]) == RED
    assert tuple(f[10, 10]) == (BG, BG, BG)  # the very corner is cut by the radius
    assert tuple(f[30, 10]) == RED  # but the middle of the left edge is filled


def test_corners_are_antialiased():
    f = canvas()
    draw_rounded_rect(f, 10, 10, 80, 40, 15, fill=RED)
    red_channel = f[:, :, 2]
    in_between = (red_channel > BG) & (red_channel < 255)
    assert in_between.any()  # edge pixels are blended, not just all-or-nothing


def test_outline_only_leaves_the_inside_untouched():
    f = canvas()
    draw_rounded_rect(f, 10, 10, 80, 40, 10, outline=RED, thickness=3)
    assert tuple(f[30, 50]) == (BG, BG, BG)
    assert tuple(f[30, 10]) == RED


def test_fill_and_outline_use_their_own_colors():
    f = canvas()
    draw_rounded_rect(
        f, 10, 10, 80, 40, 10, fill=(255, 0, 0), outline=(0, 255, 0), thickness=3
    )
    assert tuple(f[30, 50]) == (255, 0, 0)
    assert tuple(f[30, 10]) == (0, 255, 0)


def test_radius_zero_is_a_plain_rectangle():
    f = canvas()
    draw_rounded_rect(f, 10, 10, 20, 20, 0, fill=RED)
    assert tuple(f[10, 10]) == RED and tuple(f[29, 29]) == RED
    assert tuple(f[30, 30]) == (BG, BG, BG)


def test_huge_radius_gives_a_pill_without_crashing():
    f = canvas()
    draw_rounded_rect(
        f, 10, 20, 80, 20, 500, fill=RED
    )  # radius is limited to half the height
    assert tuple(f[30, 50]) == RED
    assert tuple(f[20, 10]) == (BG, BG, BG)


def test_alpha_blends_with_the_background():
    f = canvas()
    draw_rounded_rect(f, 10, 10, 80, 40, 10, fill=(110, 110, 110), alpha=0.5)
    assert tuple(f[30, 50]) == (60, 60, 60)


def test_clipped_partly_or_fully_outside_does_not_crash():
    f = canvas()
    draw_rounded_rect(f, -30, -10, 60, 40, 12, fill=RED)
    assert tuple(f[5, 5]) == RED
    g = canvas()
    draw_rounded_rect(g, 500, 500, 60, 40, 12, fill=RED)
    assert (g == BG).all()


def test_empty_or_negative_size_is_a_noop():
    f = canvas()
    draw_rounded_rect(f, 10, 10, 0, 20, 5, fill=RED)
    draw_rounded_rect(f, 10, 10, 20, -3, 5, fill=RED)
    assert (f == BG).all()


def test_outline_thicker_than_the_shape_does_not_crash():
    f = canvas()
    draw_rounded_rect(f, 10, 10, 8, 8, 3, outline=RED, thickness=20)
    assert f.any()


def test_bad_image_is_rejected():
    with pytest.raises(ValueError):
        draw_rounded_rect(np.zeros((10, 10), dtype=np.uint8), 0, 0, 5, 5, 2, fill=RED)


# ---- vertical_gradient -------------------------------------------------------
def test_gradient_shape_and_end_colors():
    g = vertical_gradient(30, 11, (0, 0, 0), (100, 50, 200))
    assert g.shape == (11, 30, 3) and g.dtype == np.uint8
    assert tuple(g[0, 5]) == (0, 0, 0) and tuple(g[-1, 5]) == (100, 50, 200)


def test_gradient_is_the_same_on_every_column_and_monotonic():
    g = vertical_gradient(20, 50, (10, 10, 10), (200, 200, 200))
    assert (g == g[:, :1, :]).all()
    assert (np.diff(g[:, 0, 0].astype(int)) >= 0).all()


def test_gradient_height_one_and_invalid_sizes():
    assert vertical_gradient(5, 1, (7, 7, 7), (9, 9, 9)).shape == (1, 5, 3)
    with pytest.raises(ValueError):
        vertical_gradient(0, 10, (0, 0, 0), (1, 1, 1))
    with pytest.raises(ValueError):
        vertical_gradient(10, -1, (0, 0, 0), (1, 1, 1))
