"""Tests for disk / ring primitives and text helpers."""

import numpy as np
import pytest

from whiteboard.common.drawing import draw_disk, draw_ring, draw_text, text_size


def blank(h=40, w=40):
    return np.zeros((h, w, 3), dtype=np.uint8)


def test_disk_area_is_close_to_pi_r2():
    f = blank()
    draw_disk(f, 20, 20, 10, (255, 255, 255))
    area = int((f[:, :, 0] == 255).sum())
    assert abs(area - np.pi * 100) < 20  # discrete disk ~ pi r^2
    assert (f[20, 20] == 255).all() and (f[20, 31] == 0).all()


def test_disk_clipped_at_border_and_outside():
    f = blank()
    draw_disk(f, 0, 0, 8, (7, 7, 7))  # quarter disk visible, no crash
    assert (f[0, 0] == 7).all() and f.sum() > 0
    g = blank()
    draw_disk(g, 500, 500, 8, (7, 7, 7))  # fully outside
    assert g.sum() == 0


def test_disk_radius_zero_is_one_pixel_and_negative_is_noop():
    f = blank()
    draw_disk(f, 5, 5, 0, (9, 9, 9))
    assert int((f[:, :, 0] == 9).sum()) == 1
    g = blank()
    draw_disk(g, 5, 5, -3, (9, 9, 9))
    assert g.sum() == 0


def test_ring_is_hollow():
    f = blank()
    draw_ring(f, 20, 20, 10, 2, (255, 255, 255))
    assert (f[20, 20] == 0).all()  # center empty
    assert (f[20, 30] == 255).all()  # on the circle
    assert (f[20, 35] == 0).all()  # outside


def test_ring_invalid_thickness_is_noop():
    f = blank()
    draw_ring(f, 20, 20, 10, 0, (255, 255, 255))
    assert f.sum() == 0


def test_text_size_grows_with_scale_and_length():
    w1, h1 = text_size("Menu", 1.0)
    w2, h2 = text_size("Menu", 2.0)
    assert w2 > w1 and h2 > h1
    assert text_size("Menu Menu", 1.0)[0] > w1


def test_draw_text_changes_pixels_inside_box():
    f = blank(60, 200)
    draw_text(f, "Hello", (10, 10), 1.0, (255, 255, 255), 2, "topleft")
    assert f.sum() > 0
    w, _ = text_size("Hello", 1.0, 2)
    assert f[:, 10 + w + 20 :].sum() == 0  # nothing drawn far right of the text


def test_draw_text_center_anchor_is_centered():
    f = blank(100, 200)
    draw_text(f, "OK", (100, 50), 1.0, (255, 255, 255), 2, "center")
    ys, xs = np.nonzero(f[:, :, 0])
    assert abs(xs.mean() - 100) < 8 and abs(ys.mean() - 50) < 8


def test_draw_text_bad_anchor():
    with pytest.raises(ValueError):
        draw_text(blank(), "x", (0, 0), anchor="middle")
