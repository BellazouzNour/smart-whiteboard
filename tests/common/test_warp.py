import numpy as np

from whiteboard.common.warp import WarpMap, warp_perspective

IMG = np.random.default_rng(0).integers(0, 255, (60, 80, 3), dtype=np.uint8)


def test_identity_warp_returns_the_same_image():
    out = warp_perspective(IMG, np.eye(3), (80, 60))
    assert np.array_equal(out, IMG)


def test_translation_moves_pixels_and_leaves_black_outside():
    H = np.array([[1, 0, 10], [0, 1, 5], [0, 0, 1]], float)  # source -> output: +10 x, +5 y
    out = warp_perspective(IMG, H, (80, 60), method="nearest")
    assert np.array_equal(out[5:, 10:], IMG[:-5, :-10])
    assert out[:5].max() == 0 and out[:, :10].max() == 0


def test_flat_colour_stays_flat_and_wrong_size_is_refused():
    flat = np.full((60, 80, 3), 200, np.uint8)
    H = np.array([[0.9, 0.1, 5], [0.0, 0.8, 3], [1e-4, 0, 1]], float)
    out = WarpMap(H, (80, 60), (80, 60)).apply(flat)
    assert set(np.unique(out[out > 0])) == {200}
    try:
        WarpMap(H, (80, 60), (80, 60)).apply(np.zeros((10, 10, 3), np.uint8))
        raise AssertionError("size mismatch must be refused")
    except ValueError:
        pass