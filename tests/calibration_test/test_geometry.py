import numpy as np
import pytest

from whiteboard.calibration import (
    apply_homography,
    build_calibration,
    estimate_homography,
    reprojection_error,
)
from whiteboard.common.types import BoardSpec


def test_dlt_recovers_projective_transform():
    src = np.array([[10, 20], [400, 15], [420, 300], [5, 310]], float)
    expected = np.array([[1.4, 0.1, 20], [0.05, 1.8, 30], [0.0005, 0.0002, 1]], float)
    from whiteboard.calibration.geometry import apply_homography as apply

    dst = apply(expected, src)
    H = estimate_homography(src, dst)
    assert np.allclose(apply(H, src), dst, atol=1e-7)
    assert reprojection_error(H, src, dst) < 1e-7


def test_dlt_rejects_collinear_points():
    p = np.array([[0, 0], [1, 0], [2, 0], [3, 0]], float)
    with pytest.raises(ValueError):
        estimate_homography(p, p)


def test_apply_rejects_infinity():
    H = np.array([[1, 0, 0], [0, 1, 0], [1, 0, 0]], float)
    with pytest.raises(ValueError):
        apply_homography(H, np.array([[0, 1]], float))


def test_build_calibration_rejects_crossed_corners():
    with pytest.raises(ValueError):
        build_calibration(
            np.array([[0, 0], [0, 100], [100, 100], [100, 0]], float),
            BoardSpec(1280, 720),
        )


def test_calibration_save_and_load_round_trip(tmp_path):
    from whiteboard.calibration import load_calibration, save_calibration

    corners = np.array([[100, 80], [1100, 100], [1080, 650], [90, 640]], float)
    result = build_calibration(corners, BoardSpec(1280, 720), (1280, 720), 0.95)
    path = tmp_path / "calibration.json"
    save_calibration(result, path)
    loaded = load_calibration(path)
    assert loaded.board == result.board
    assert np.allclose(loaded.homography, result.homography)
    assert np.allclose(loaded.image_corners, result.image_corners)
