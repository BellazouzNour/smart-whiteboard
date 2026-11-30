"""Tests for our own resize / sample functions."""

import numpy as np
import pytest

from whiteboard.content import resize
from whiteboard.content.resize import sample


def img(h, w, value=0):
    return np.full((h, w, 3), value, dtype=np.uint8)


def gradient(h=4, w=6):
    rng = np.random.default_rng(0)
    return rng.integers(0, 256, size=(h, w, 3), dtype=np.uint8)


# ---- output shape and exactness ----------------------------------------------
@pytest.mark.parametrize("method", ["nearest", "bilinear"])
def test_output_size_is_width_by_height(method):
    out = resize(gradient(10, 20), (7, 3), method)
    assert out.shape == (3, 7, 3) and out.dtype == np.uint8


@pytest.mark.parametrize("method", ["nearest", "bilinear"])
def test_same_size_returns_the_same_image(method):
    a = gradient()
    assert np.array_equal(resize(a, (6, 4), method), a)


@pytest.mark.parametrize("method", ["nearest", "bilinear"])
def test_constant_image_stays_constant(method):
    out = resize(img(5, 8, 77), (31, 17), method)
    assert (out == 77).all()


# ---- nearest -----------------------------------------------------------------
def test_nearest_upscale_by_two_duplicates_pixels():
    a = gradient(3, 3)
    out = resize(a, (6, 6), "nearest")
    assert np.array_equal(out[::2, ::2], a) and np.array_equal(out[1::2, 1::2], a)


def test_nearest_never_creates_new_colors():
    a = gradient(4, 4)
    out = resize(a, (13, 9), "nearest")
    original = {tuple(p) for p in a.reshape(-1, 3)}
    assert {tuple(p) for p in out.reshape(-1, 3)} <= original


# ---- bilinear ----------------------------------------------------------------
def test_bilinear_interpolates_between_two_pixels():
    a = np.array([[[0, 0, 0], [100, 100, 100]]], dtype=np.uint8)  # 2x1 image
    out = resize(a, (4, 1), "bilinear")
    assert [int(v) for v in out[0, :, 0]] == [0, 25, 75, 100]  # weights 0, 1/4, 3/4, 1


def test_bilinear_stays_within_the_range_of_the_source():
    a = gradient(5, 5)
    out = resize(a, (23, 19), "bilinear")
    assert out.min() >= a.min() and out.max() <= a.max()


def test_one_pixel_image_can_be_enlarged():
    out = resize(img(1, 1, 200), (9, 4), "bilinear")
    assert out.shape == (4, 9, 3) and (out == 200).all()


def test_shrinking_to_one_pixel_works():
    out = resize(gradient(8, 8), (1, 1))
    assert out.shape == (1, 1, 3)


def test_very_thin_and_very_wide_targets():
    a = gradient(6, 6)
    assert resize(a, (60, 1)).shape == (1, 60, 3)
    assert resize(a, (1, 60)).shape == (60, 1, 3)


# ---- sample (used by the zoom) -------------------------------------------------
def test_sample_clamps_positions_outside_the_image():
    a = gradient(4, 4)
    out = sample(a, np.array([-50.0, 99.0]), np.array([-5.0, 77.0]), "bilinear")
    assert np.array_equal(out[0, 0], a[0, 0]) and np.array_equal(out[1, 1], a[3, 3])


def test_sample_unknown_method():
    with pytest.raises(ValueError):
        sample(gradient(), np.array([0.0]), np.array([0.0]), "bicubic")


# ---- errors ------------------------------------------------------------------
def test_invalid_sizes_rejected():
    with pytest.raises(ValueError):
        resize(gradient(), (0, 5))
    with pytest.raises(ValueError):
        resize(gradient(), (5, -1))


def test_invalid_images_rejected():
    with pytest.raises(ValueError):
        resize(np.zeros((4, 4), dtype=np.uint8), (2, 2))  # grayscale
    with pytest.raises(ValueError):
        resize(np.zeros((4, 4, 3), dtype=np.float32), (2, 2))  # wrong dtype
    with pytest.raises(ValueError):
        resize(np.zeros((0, 4, 3), dtype=np.uint8), (2, 2))  # empty


def test_unknown_method_rejected():
    with pytest.raises(ValueError):
        resize(gradient(), (3, 3), "lanczos")
