"""Tests for ImageViewer: fit, zoom around a point, limits, pan, reset, loading, cache."""

import cv2
import numpy as np
import pytest

from whiteboard.common.types import BoardSpec
from whiteboard.content import ImageViewer, ViewerConfig

BOARD = BoardSpec(1280, 720)
BG = (250, 244, 238)  # light background of the viewer


def halves(h=100, w=200):
    """Left half red, right half blue (BGR)."""
    a = np.zeros((h, w, 3), dtype=np.uint8)
    a[:, : w // 2] = (0, 0, 255)
    a[:, w // 2 :] = (255, 0, 0)
    return a


def viewer(image=None, **cfg):
    v = ImageViewer(BOARD, ViewerConfig(**cfg) if cfg else None)
    if image is not None:
        v.set_image(image)
    return v


def px(frame, x, y):
    return tuple(int(c) for c in frame[y, x])


# ---- fit ---------------------------------------------------------------------
def test_wide_image_is_fitted_and_letterboxed_top_and_bottom():
    v = viewer(
        halves(100, 200)
    )  # 2:1 on a 16:9 board -> full width, bars above and below
    f = v.render()
    assert f.shape == (720, 1280, 3)
    assert v.scale == pytest.approx(6.4)
    assert px(f, 600, 5) == BG and px(f, 600, 715) == BG  # bars
    assert px(f, 300, 360) == (0, 0, 255) and px(f, 900, 360) == (255, 0, 0)


def test_tall_image_is_letterboxed_left_and_right():
    v = viewer(halves(200, 100))
    f = v.render()
    assert px(f, 5, 360) == BG and px(f, 1275, 360) == BG
    assert px(f, 640, 360) != BG


def test_image_same_ratio_as_board_fills_it_all():
    v = viewer(np.full((72, 128, 3), 90, dtype=np.uint8))
    assert (v.render() == 90).all()


def test_tiny_and_extreme_images_do_not_crash():
    for shape in [(1, 1), (1, 5000), (5000, 1), (3, 3)]:
        v = viewer(np.full((*shape, 3), 120, dtype=np.uint8))
        v.zoom_in((10, 10))
        assert v.render().shape == (720, 1280, 3)


def test_no_image_shows_background_and_a_message():
    v = viewer()
    f = v.render()
    assert f.shape == (720, 1280, 3) and (f != 250).any()
    assert not v.has_image and v.scale == 0.0 and v.image_xy_at((5, 5)) is None


def test_zoom_and_pan_without_image_do_nothing():
    v = viewer()
    v.zoom_in()
    v.zoom_out()
    v.pan(10, 10)
    v.reset_view()
    assert v.zoom == 1.0


# ---- zoom --------------------------------------------------------------------
def test_zoom_in_increases_scale_by_the_step():
    v = viewer(halves())
    s0 = v.scale
    v.zoom_in()
    assert v.zoom == pytest.approx(1.5) and v.scale == pytest.approx(s0 * 1.5)


def test_zoom_keeps_the_point_under_the_center_fixed():
    v = viewer(halves(100, 200))
    for center in [(900.0, 360.0), (400.0, 300.0), (640.0, 360.0)]:
        v.reset_view()
        before = v.image_xy_at(center)
        v.zoom_in(center)
        after = v.image_xy_at(center)
        assert after == pytest.approx(before)


def test_default_center_is_the_middle_of_the_board():
    v = viewer(halves())
    before = v.image_xy_at((640, 360))
    v.zoom_in()
    assert v.image_xy_at((640, 360)) == pytest.approx(before)


def test_zoom_is_limited_to_max_zoom_and_to_the_fitted_view():
    v = viewer(halves(), max_zoom=4.0)
    for _ in range(20):
        v.zoom_in()
    assert v.zoom == 4.0
    for _ in range(20):
        v.zoom_out()
    assert v.zoom == 1.0


def test_zoom_out_at_the_fitted_view_changes_nothing():
    v = viewer(halves())
    before = v.render().copy()
    v.zoom_out()
    assert v.zoom == 1.0 and np.array_equal(v.render(), before)


def test_zoom_center_outside_the_board_is_clamped():
    v = viewer(halves())
    v.zoom_in((-500.0, 9000.0))
    assert v.zoom == pytest.approx(1.5)
    assert v.render().shape == (720, 1280, 3)


def test_zoomed_view_never_shows_outside_the_image():
    v = viewer(halves(100, 200))
    v.zoom_in((1279.0, 719.0))  # bottom-right corner
    v.zoom_in((1279.0, 719.0))
    f = v.render()
    assert (
        not (f == np.array(BG)).all(axis=2).any()
    )  # no background visible: fully inside the image


def test_zoomed_image_shows_the_correct_part():
    v = viewer(halves(100, 200))  # red | blue
    v.zoom_in((1279.0, 360.0))
    v.zoom_in(
        (1279.0, 360.0)
    )  # zoomed on the right edge: only blue visible at the right
    f = v.render()
    assert px(f, 1270, 360) == (255, 0, 0)


# ---- pan ---------------------------------------------------------------------
def test_pan_moves_the_content_with_the_pointer():
    v = viewer(halves(100, 200))
    v.zoom_in((640.0, 360.0))
    v.zoom_in((640.0, 360.0))
    p = v.image_xy_at((640, 360))
    v.pan(100, 0)  # drag right: we see what was further left
    assert v.image_xy_at((640, 360))[0] < p[0]


def test_pan_is_clamped_to_the_image():
    v = viewer(halves(100, 200))
    v.zoom_in()
    v.zoom_in()
    v.pan(-1e6, -1e6)
    v.pan(1e6, 1e6)
    f = v.render()
    assert not (f == np.array(BG)).all(axis=2).any()


def test_pan_at_the_fitted_view_does_nothing():
    v = viewer(halves())
    before = v.render().copy()
    v.pan(300, 200)
    assert np.array_equal(v.render(), before)


# ---- reset -------------------------------------------------------------------
def test_reset_view_restores_the_original_view():
    v = viewer(halves())
    original = v.render().copy()
    v.zoom_in((900.0, 300.0))
    v.pan(50, 20)
    assert not np.array_equal(v.render(), original)
    v.reset_view()
    assert v.zoom == 1.0 and np.array_equal(v.render(), original)


# ---- cache and methods -------------------------------------------------------
def test_render_is_cached_until_the_view_changes():
    v = viewer(halves())
    a = v.render()
    assert v.render() is a
    v.zoom_in()
    assert v.render() is not a


def test_nearest_method_keeps_hard_edges():
    v = viewer(halves(), method="nearest")
    v.zoom_in((640.0, 360.0))
    colors = {tuple(p) for p in v.render()[360, ::7]}
    assert colors <= {(0, 0, 255), (255, 0, 0)}


def test_bilinear_method_blends_at_the_edge_between_two_colors():
    v = viewer(halves(), method="bilinear")
    v.zoom_in((640.0, 360.0))
    v.zoom_in((640.0, 360.0))
    row = v.render()[360]
    assert any(
        0 < p[0] < 255 and 0 < p[2] < 255 for p in row
    )  # intermediate purple pixels


# ---- loading -----------------------------------------------------------------
def test_load_reads_an_image_file(tmp_path):
    path = tmp_path / "pic.png"
    cv2.imwrite(str(path), halves())
    v = viewer()
    v.load(str(path))
    assert v.has_image and px(v.render(), 300, 360) == (0, 0, 255)


def test_load_missing_or_non_image_file(tmp_path):
    v = viewer()
    with pytest.raises(FileNotFoundError):
        v.load(str(tmp_path / "nope.png"))
    fake = tmp_path / "fake.png"
    fake.write_text("this is not an image")
    with pytest.raises(FileNotFoundError):
        v.load(str(fake))
    assert not v.has_image  # a failed load leaves the viewer unchanged


def test_failed_load_keeps_the_previous_image(tmp_path):
    v = viewer(halves())
    with pytest.raises(FileNotFoundError):
        v.load(str(tmp_path / "nope.png"))
    assert v.has_image


def test_set_image_rejects_bad_arrays():
    v = viewer()
    with pytest.raises(ValueError):
        v.set_image(np.zeros((10, 10), dtype=np.uint8))
    with pytest.raises(ValueError):
        v.set_image(np.zeros((10, 10, 3), dtype=np.float32))


def test_loading_a_new_image_resets_the_view():
    v = viewer(halves())
    v.zoom_in()
    v.set_image(halves(50, 50))
    assert v.zoom == 1.0


# ---- config ------------------------------------------------------------------
def test_config_validation():
    with pytest.raises(ValueError):
        ViewerConfig(zoom_step=1.0)
    with pytest.raises(ValueError):
        ViewerConfig(max_zoom=0.5)
    with pytest.raises(ValueError):
        ViewerConfig(method="cubic")
