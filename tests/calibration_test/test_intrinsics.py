import cv2
import numpy as np
import pytest

from whiteboard.calibration import IntrinsicsError, calibrate_intrinsics

SIZE, PATTERN = (1280, 720), (9, 6)
K_TRUE = np.array([[900.0, 0, 640.0], [0, 900.0, 360.0], [0, 0, 1]])
DIST_TRUE = np.array([-0.25, 0.08, 0.0, 0.0, 0.0])  # barrel distortion


def synthetic_views(n=14, noise=0.2, seed=0):
    """Chessboard corners as a real camera with DIST_TRUE would see them (no image needed)."""
    rng = np.random.default_rng(seed)
    cols, rows = PATTERN
    grid = np.zeros((rows * cols, 3), np.float32)
    grid[:, :2] = np.mgrid[0:cols, 0:rows].T.reshape(-1, 2) * 0.03
    views = []
    for _ in range(n):
        rvec = rng.uniform(-0.5, 0.5, 3)
        tvec = np.array([rng.uniform(-0.15, 0.05), rng.uniform(-0.1, 0.05), rng.uniform(0.5, 0.9)])
        pts, _ = cv2.projectPoints(grid, rvec, tvec, K_TRUE, DIST_TRUE)
        views.append(pts.reshape(-1, 2) + rng.normal(0, noise, (len(grid), 2)))
    return views


def test_intrinsics_are_recovered_from_synthetic_views():
    intr = calibrate_intrinsics(synthetic_views(), PATTERN, SIZE)
    assert intr.rms_px < 0.5
    assert abs(intr.camera_matrix[0, 0] - 900) < 15
    assert abs(intr.dist_coeffs[0] - (-0.25)) < 0.03


def test_too_few_views_are_refused():
    with pytest.raises(IntrinsicsError):
        calibrate_intrinsics(synthetic_views(4), PATTERN, SIZE)