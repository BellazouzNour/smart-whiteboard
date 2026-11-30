"""Tests for blit / fill_rect / draw_rect_outline (no hardware needed)."""

import numpy as np
import pytest

from whiteboard.common.drawing import blit, draw_rect_outline, fill_rect


def make(h=10, w=10, value=0):
    return np.full((h, w, 3), value, dtype=np.uint8)


# ---- blit -------------------------------------------------------------------
def test_blit_normal_paste():
    dst, src = make(), make(3, 4, 200)
    blit(dst, src, 2, 5)
    assert (dst[5:8, 2:6] == 200).all()
    assert dst.sum() == 200 * 3 * 4 * 3  # nothing else touched


def test_blit_clipped_on_all_sides():
    dst, src = make(), make(6, 6, 100)
    blit(dst, src, -3, -3)  # top-left overhang
    assert (dst[:3, :3] == 100).all() and dst[3:, :].sum() == 0
    dst2 = make()
    blit(dst2, src, 7, 7)  # bottom-right overhang
    assert (dst2[7:, 7:] == 100).all() and dst2[:7, :].sum() == 0


def test_blit_fully_outside_does_nothing():
    dst = make()
    blit(dst, make(4, 4, 255), 50, 50)
    blit(dst, make(4, 4, 255), -10, 0)
    assert dst.sum() == 0


def test_blit_alpha_blend():
    dst, src = make(value=100), make(2, 2, 200)
    blit(dst, src, 0, 0, alpha=0.5)
    assert (dst[:2, :2] == 150).all()
    assert (dst[2:, :] == 100).all()


def test_blit_alpha_zero_and_clamp():
    dst = make(value=10)
    blit(dst, make(2, 2, 250), 0, 0, alpha=0.0)
    assert (dst == 10).all()
    blit(dst, make(2, 2, 250), 0, 0, alpha=5.0)  # clamped to 1.0 -> plain paste
    assert (dst[:2, :2] == 250).all()


def test_blit_rejects_bad_images():
    with pytest.raises(ValueError):
        blit(make(), np.zeros((3, 3), dtype=np.uint8), 0, 0)  # grayscale
    with pytest.raises(ValueError):
        blit(make(), np.zeros((3, 3, 3), dtype=np.float32), 0, 0)  # wrong dtype


# ---- fill_rect / outline ----------------------------------------------------
def test_fill_rect_color_and_clipping():
    dst = make()
    fill_rect(dst, 8, 8, 5, 5, (1, 2, 3))
    assert tuple(dst[9, 9]) == (1, 2, 3) and tuple(dst[7, 7]) == (0, 0, 0)


def test_fill_rect_empty_is_noop():
    dst = make()
    fill_rect(dst, 0, 0, 0, 5, (9, 9, 9))
    fill_rect(dst, 0, 0, 5, -1, (9, 9, 9))
    assert dst.sum() == 0


def test_outline_leaves_inside_untouched():
    dst = make(20, 20)
    draw_rect_outline(dst, 2, 2, 10, 10, (255, 255, 255), thickness=2)
    assert (dst[2, 2:12] == 255).all()  # top edge
    assert (dst[4:10, 4:10] == 0).all()  # inside empty
