import json
import sys
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(
    0, str(Path(__file__).parent)
)  # simulated_rig.py lives next to this file

from simulated_rig import BOARD_QUAD, SimulatedRig

from whiteboard.projector_calibration import (
    AutoCalibrationConfig,
    AutoCalibrator,
    CalibrationError,
    CalibrationStep,
    check_camera_size,
    warp_for_projector,
)
from whiteboard.projector_calibration import (
    load_projector_calibration as load_calibration,
)
from whiteboard.projector_calibration import (
    save_projector_calibration as save_calibration,
)
from whiteboard.projector_calibration.core import (
    BoardDetectionConfig,
    StableQuad,
    apply_homography,
    estimate_homography,
    find_board_quad,
    homography_is_proper,
    order_corners,
    polygon_area,
    quad_angles_deg,
)

FAST = AutoCalibrationConfig(
    settle_frames=2, average_frames=6, attempts=1, retry_delay_s=0.0
)


def run(rig, cfg=FAST):
    return AutoCalibrator(rig, rig, cfg).run()


# ------------------------------------------------------------------ homography
def test_homography_exact_from_4_points():
    H_true = np.array([[1.1, 0.12, 30.0], [-0.08, 0.95, 12.0], [1e-4, -5e-5, 1.0]])
    src = np.array([[0, 0], [1280, 0], [1280, 720], [0, 720]], float)
    dst = apply_homography(H_true, src)
    H = estimate_homography(src, dst)
    probe = np.array([[100, 50], [640, 360], [1200, 700]], float)
    assert (
        np.abs(apply_homography(H, probe) - apply_homography(H_true, probe)).max()
        < 1e-6
    )


def test_homography_least_squares_matches_opencv():
    rng = np.random.default_rng(1)
    H_true = np.array([[0.9, 0.05, 100.0], [-0.03, 1.05, 40.0], [2e-5, 1e-5, 1.0]])
    src = rng.uniform(0, 1000, (54, 2))
    dst = apply_homography(H_true, src) + rng.normal(0, 0.3, (54, 2))
    H = estimate_homography(src, dst)
    Hcv, _ = cv2.findHomography(src, dst, 0)
    probe = rng.uniform(0, 1000, (20, 2))
    assert (
        np.abs(apply_homography(H, probe) - apply_homography(Hcv, probe)).max() < 0.05
    )


def test_homography_rejects_degenerate_points():
    src = np.array([[0, 0], [10, 0], [20, 0], [30, 0]], float)  # aligned
    with pytest.raises(CalibrationError):
        estimate_homography(src, src)


def test_homography_is_proper_detects_folding():
    H = np.array([[1, 0, 0], [0, 1, 0], [0.01, 0, 1.0]])
    assert homography_is_proper(H, np.array([[10, 10], [50, 20]], float))
    assert not homography_is_proper(
        H, np.array([[10, 10], [-200, 20]], float)
    )  # w changes sign


# ------------------------------------------------------------------ geometry helpers
def test_order_corners_and_geometry():
    shuffled = BOARD_QUAD[[2, 0, 3, 1]]
    assert np.allclose(order_corners(shuffled), BOARD_QUAD)
    assert polygon_area(np.array([[0, 0], [4, 0], [4, 3], [0, 3]], float)) == 12
    assert np.allclose(
        quad_angles_deg(np.array([[0, 0], [4, 0], [4, 3], [0, 3]], float)), 90
    )


def test_stable_quad():
    s = StableQuad(5, 2.0)
    for _ in range(4):
        assert s.push(BOARD_QUAD) is None
    assert np.allclose(s.push(BOARD_QUAD), BOARD_QUAD)
    s.push(None)
    assert s.push(BOARD_QUAD) is None  # buffer reset


# ------------------------------------------------------------------ board detection
def test_board_detection_subpixel():
    rig = SimulatedRig()
    img = rig.render_with(np.zeros((720, 1280, 3), np.uint8))
    refined = find_board_quad(img)
    coarse = find_board_quad(img, BoardDetectionConfig(refine=False))
    assert refined is not None and coarse is not None
    e_ref = np.linalg.norm(refined - BOARD_QUAD, axis=1).max()
    e_coarse = np.linalg.norm(coarse - BOARD_QUAD, axis=1).max()
    print(f"corner error: refined {e_ref:.2f} px, coarse {e_coarse:.2f} px")
    assert e_ref < 1.0
    assert e_ref <= e_coarse


# ------------------------------------------------------------------ full procedure
def test_full_automatic_calibration_on_simulated_rig():
    rig = SimulatedRig()
    out = run(rig)
    assert out.ok, out.message
    res = out.result
    assert res.projector_covers_board
    assert res.camera_size == (1280, 720)
    print("metrics:", {k: round(v, 3) for k, v in res.metrics.items()})
    # camera -> board mapping vs ground truth
    board_pts = np.array(
        [[0, 0], [1279, 0], [640, 360], [200, 600], [1000, 100]], float
    )
    cam_pts = rig.board_to_cam(board_pts)
    err = np.linalg.norm(
        apply_homography(res.H_cam_to_board, cam_pts) - board_pts, axis=1
    )
    print("mapping error (board units):", err.round(2))
    assert err.max() < 3.0


def test_warped_interface_lands_on_the_board():
    rig = SimulatedRig()
    res = run(rig).result
    white = np.full((720, 1280, 3), 255, np.uint8)
    seen = rig.render_with(warp_for_projector(white, res))
    dark = rig.render_with(np.zeros((720, 1280, 3), np.uint8))
    lit = (seen.astype(int) - dark.astype(int))[:, :, 0] > 40
    board_mask = np.zeros(lit.shape, np.uint8)
    cv2.fillConvexPoly(board_mask, np.round(BOARD_QUAD).astype(np.int32), 1)
    board_mask = board_mask.astype(bool)
    iou = (lit & board_mask).sum() / (lit | board_mask).sum()
    print("IoU lit area / board:", round(float(iou), 4))
    assert iou > 0.97


def test_noisier_camera_still_calibrates():
    out = run(SimulatedRig(noise=4.0, seed=3))
    assert out.ok, out.message


# ------------------------------------------------------------------ refusals name the failing step
def test_fails_in_step1_when_no_board():
    out = run(SimulatedRig(board_albedo=0.5), replace(FAST, board_timeout_frames=40))
    assert (
        not out.ok and out.failed_step is CalibrationStep.BOARD and out.result is None
    )


def test_fails_in_step2_when_projector_not_seen():
    out = run(SimulatedRig(projector_connected=False))
    assert not out.ok and out.failed_step is CalibrationStep.PROJECTION
    assert "does not see the projected pattern" in out.message


def test_fails_in_step2_when_projection_does_not_cover_board():
    small = np.array([[300, 160], [980, 190], [1000, 560], [280, 540]], float)
    out = run(SimulatedRig(proj_quad=small))
    assert not out.ok and out.failed_step is CalibrationStep.PROJECTION
    assert "does not cover" in out.message


class DriftWhenDotsShown(SimulatedRig):
    """The projection shifts by 25 px exactly when the validation dots appear."""

    def show(self, image_bgr):
        white = (image_bgr[:, :, 0] > 200).mean()
        if 0 < white < 0.02:  # a few small bright dots, nothing else
            self.drift_after_frames = 0
        super().show(image_bgr)


def test_fails_in_step3_when_scene_moves():
    out = run(DriftWhenDotsShown())
    assert not out.ok and out.failed_step is CalibrationStep.VALIDATION, out
    print("step 3 refusal:", out.message)


def test_pattern_order_is_resolved_whatever_the_detector_order():
    from simulated_rig import SimulatedRig as Rig

    from whiteboard.projector_calibration.core import (
        find_pattern_corners,
        make_chessboard_pattern,
        order_pattern_corners,
        pattern_difference_image,
    )

    rig = Rig()
    pattern, known = make_chessboard_pattern((1280, 720))
    shown = np.mean(
        [cv2.cvtColor(rig.render_with(pattern), cv2.COLOR_BGR2GRAY) for _ in range(6)],
        axis=0,
    )
    inverted = np.mean(
        [
            cv2.cvtColor(rig.render_with(cv2.bitwise_not(pattern)), cv2.COLOR_BGR2GRAY)
            for _ in range(6)
        ],
        axis=0,
    )
    diff = pattern_difference_image(shown, inverted)
    corners = find_pattern_corners(diff)
    truth = apply_homography(rig.H_proj_to_cam, known)
    for detected in (corners, corners[::-1]):
        ordered = order_pattern_corners(detected, known, diff, (1280, 720))
        assert (
            np.linalg.norm(ordered - truth, axis=1).max() < 1.5
        )  # same assignment as the truth


def test_retries_are_bounded():
    out = run(
        SimulatedRig(projector_connected=False),
        replace(FAST, attempts=2, retry_delay_s=0.0),
    )
    assert not out.ok and out.attempts == 2 and "after 2 attempts" in out.message


# ------------------------------------------------------------------ save / load
def test_save_load_roundtrip_and_corruption(tmp_path):
    res = run(SimulatedRig()).result
    p = tmp_path / "cal" / "calibration.json"
    save_calibration(res, p)
    back = load_calibration(p)
    assert np.allclose(back.H_cam_to_board, res.H_cam_to_board)
    assert back.metrics["dots_mean_error_board_units"] == pytest.approx(
        res.metrics["dots_mean_error_board_units"]
    )
    assert not list(p.parent.glob("*.tmp"))
    p.write_text("{not json")
    with pytest.raises(CalibrationError):
        load_calibration(p)
    d = json.loads(json.dumps({"board_spec": [1280, 720]}))
    p.write_text(json.dumps(d))
    with pytest.raises(CalibrationError):
        load_calibration(p)
    with pytest.raises(FileNotFoundError):
        load_calibration(tmp_path / "missing.json")


def test_camera_size_mismatch_is_refused():
    res = run(SimulatedRig()).result
    check_camera_size(res, (720, 1280, 3))
    with pytest.raises(CalibrationError):
        check_camera_size(res, (480, 640, 3))

# ------------------------------------------------------------------ manual corners (safety net)
def test_manual_corners_work_when_automatic_detection_fails():
    dark = SimulatedRig(board_albedo=0.5)  # board as dark as the wall: nothing to detect
    assert not run(dark, replace(FAST, board_timeout_frames=40)).ok
    rig = SimulatedRig()  # same room, but now we "click" the 4 corners (a bit imprecise)
    clicked = BOARD_QUAD + np.array([[1.5, -1.0], [-1.0, 1.2], [0.8, 0.9], [-1.2, -0.7]])
    out = AutoCalibrator(rig, rig, FAST).run(manual_quad=clicked[[2, 0, 3, 1]])  # any order
    assert out.ok, out.message


def test_manual_corners_that_make_no_sense_are_refused():
    bad = np.array([[0, 0], [100, 0], [200, 0], [300, 0]], float)
    rig = SimulatedRig()
    out = AutoCalibrator(rig, rig, FAST).run_once(manual_quad=bad)
    assert not out.ok and out.failed_step is CalibrationStep.BOARD


# ------------------------------------------------------------------ wall mode
def test_wall_mode_needs_no_board():
    rig = SimulatedRig(board_albedo=0.5)  # bare wall
    out = run(rig, replace(FAST, wall_mode=True))
    assert out.ok, out.message
    res = out.result
    pw, ph = res.projector_size
    probe_proj = np.array([[0, 0], [pw - 1, 0], [640, 360], [200, 600]], float)
    cam = apply_homography(rig.H_proj_to_cam, probe_proj)
    back = apply_homography(res.H_cam_to_board, cam)
    assert np.abs(back - probe_proj).max() < 2.0  # board unit == projector pixel


def test_wall_mode_works_when_projector_is_smaller_than_the_board():
    small = np.array([[300, 160], [980, 190], [1000, 560], [280, 540]], float)
    assert not run(SimulatedRig(proj_quad=small)).ok  # normal mode refuses
    out = run(SimulatedRig(proj_quad=small), replace(FAST, wall_mode=True))
    assert out.ok, out.message


# ------------------------------------------------------------------ own warp vs OpenCV
def test_numpy_warp_matches_opencv():
    res = run(SimulatedRig()).result
    rng = np.random.default_rng(0)
    ui = cv2.GaussianBlur(rng.integers(0, 255, (720, 1280, 3), dtype=np.uint8), (0, 0), 2)
    ours = warp_for_projector(ui, res, backend="numpy")
    ref = warp_for_projector(ui, res, backend="opencv")
    inner = cv2.erode((ref.sum(axis=2) > 0).astype(np.uint8), np.ones((5, 5))) > 0
    diff = np.abs(ours.astype(int) - ref.astype(int))[inner]
    assert diff.max() <= 2  # same maths, only rounding differs
    assert ours[~(cv2.dilate((ref.sum(axis=2) > 0).astype(np.uint8), np.ones((5, 5))) > 0)].max() == 0


def test_unknown_warp_backend_is_refused():
    res = run(SimulatedRig()).result
    with pytest.raises(ValueError):
        warp_for_projector(np.zeros((720, 1280, 3), np.uint8), res, backend="gpu")
