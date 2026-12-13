"""Numerical geometry for camera-image to board homographies."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.types import BoardSpec, FloatArray

_EPS = 1e-10


def _points(points: NDArray, name: str) -> NDArray[np.float64]:
    p = np.asarray(points, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 2 or len(p) < 4 or not np.isfinite(p).all():
        raise ValueError(f"{name} must be a finite (N, 2) array with N >= 4")
    return p


def _normalise(
    points: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    centre = points.mean(axis=0)
    distances = np.linalg.norm(points - centre, axis=1)
    mean_distance = float(distances.mean())
    if mean_distance < _EPS:
        raise ValueError("Degenerate point set: all points are coincident")
    scale = np.sqrt(2.0) / mean_distance
    T = np.array(
        [[scale, 0, -scale * centre[0]], [0, scale, -scale * centre[1]], [0, 0, 1]],
        dtype=np.float64,
    )
    homog = np.column_stack((points, np.ones(len(points))))
    norm = (T @ homog.T).T[:, :2]
    return norm, T


def estimate_homography(src_pts: FloatArray, dst_pts: FloatArray) -> FloatArray:
    """Estimate source-to-destination H with Hartley-normalised DLT and SVD."""
    src, dst = _points(src_pts, "src_pts"), _points(dst_pts, "dst_pts")
    if src.shape != dst.shape:
        raise ValueError("src_pts and dst_pts must have the same shape")
    sn, Ts = _normalise(src)
    dn, Td = _normalise(dst)
    rows = []
    for (x, y), (u, v) in zip(sn, dn):
        rows.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        rows.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    A = np.asarray(rows, dtype=np.float64)
    _, singular, vh = np.linalg.svd(A, full_matrices=True)
    # For exactly four pairs A is 8x9; the nullspace is the last row of Vh.
    if np.linalg.matrix_rank(A, tol=singular[0] * 1e-12) < 8:
        raise ValueError("Degenerate correspondences: DLT design matrix has rank < 8")
    Hn = vh[-1].reshape(3, 3)
    H = np.linalg.inv(Td) @ Hn @ Ts
    if abs(H[2, 2]) > _EPS:
        H = H / H[2, 2]
    else:
        norm = np.linalg.norm(H)
        if norm < _EPS:
            raise ValueError("Could not normalise homography")
        H = H / norm
    if not np.isfinite(H).all() or abs(np.linalg.det(H)) < 1e-14:
        raise ValueError("Estimated homography is singular or non-finite")
    return H


def apply_homography(H: FloatArray, pts: FloatArray) -> FloatArray:
    """Apply H to (N,2) points; reject points at infinity."""
    h = np.asarray(H, dtype=np.float64)
    p = np.asarray(pts, dtype=np.float64)
    if h.shape != (3, 3) or p.ndim != 2 or p.shape[1] != 2:
        raise ValueError("Expected H shape (3,3) and points shape (N,2)")
    q = (h @ np.column_stack((p, np.ones(len(p)))).T).T
    w = q[:, 2]
    if np.any(np.abs(w) < 1e-10) or not np.isfinite(q).all():
        raise ValueError("Homography maps at least one point to infinity")
    out = q[:, :2] / w[:, None]
    if not np.isfinite(out).all():
        raise ValueError("Non-finite projected coordinates")
    return out


def reprojection_error(
    H: FloatArray, src_pts: FloatArray, dst_pts: FloatArray
) -> float:
    """Return mean Euclidean reprojection error in destination units."""
    predicted = apply_homography(H, src_pts)
    target = np.asarray(dst_pts, dtype=np.float64)
    if predicted.shape != target.shape:
        raise ValueError("Point arrays must have matching shapes")
    return float(np.linalg.norm(predicted - target, axis=1).mean())


def board_corners(board: BoardSpec) -> FloatArray:
    """Return TL, TR, BR, BL board coordinates."""
    return np.array(
        [
            [0.0, 0.0],
            [board.width - 1.0, 0.0],
            [board.width - 1.0, board.height - 1.0],
            [0.0, board.height - 1.0],
        ],
        dtype=np.float64,
    )


def order_corners(pts: FloatArray) -> FloatArray | None:
    """Order 4 points as top-left, top-right, bottom-right, bottom-left.

    top-left: smallest x+y      bottom-right: largest x+y
    top-right: smallest y-x     bottom-left: largest y-x
    Returns None if two roles pick the same point (degenerate quad).
    """
    pts = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
    if len(pts) != 4:
        return None
    s = pts.sum(axis=1)
    d = pts[:, 1] - pts[:, 0]
    idx = [int(np.argmin(s)), int(np.argmin(d)), int(np.argmax(s)), int(np.argmax(d))]
    if len(set(idx)) != 4:
        return None
    return pts[idx]