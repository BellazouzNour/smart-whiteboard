"""Tests for the calibration checks of demo mode (the files are made by the simulated rig of the
projector calibration tests, so the real file formats and the real checks are used; no hardware)."""

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from whiteboard.app import AppConfig, CalibrationFiles, DemoSetupError
from whiteboard.app.demo_sources import build_demo_pointer, load_demo_calibration
from whiteboard.calibration import build_calibration, save_calibration
from whiteboard.common.types import BoardSpec
from whiteboard.projector_calibration import (
    AutoCalibrationConfig,
    AutoCalibrator,
    save_projector_calibration,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "projector_calibration"))
from simulated_rig import SimulatedRig

FAST = AutoCalibrationConfig(
    settle_frames=2, average_frames=6, attempts=1, retry_delay_s=0.0
)


@pytest.fixture(scope="module")
def accepted():
    rig = SimulatedRig()
    outcome = AutoCalibrator(rig, rig, FAST).run()
    assert outcome.ok, outcome.message
    return outcome.result


@pytest.fixture
def files(tmp_path, accepted):
    board = tmp_path / "board.json"
    projector = tmp_path / "projector.json"
    save_calibration(
        build_calibration(
            accepted.board_quad_cam, accepted.board_spec, accepted.camera_size
        ),
        board,
    )
    save_projector_calibration(accepted, projector)
    return board, projector


def config_for(board, projector) -> AppConfig:
    return AppConfig(
        mode="demo", calibration=CalibrationFiles(str(board), str(projector), intrinsics_file=None)
    )


def test_valid_calibration_gives_a_pointer_calibration_and_a_prewarp(files):
    calibration, output = load_demo_calibration(config_for(*files))
    assert calibration.board == BoardSpec(1280, 720)
    frame = np.full((720, 1280, 3), 200, np.uint8)
    warped = output(frame)
    assert warped.shape == (720, 1280, 3)
    assert warped[0, 0].sum() == 0  # outside the board the projector stays black


def test_no_prewarp_when_the_projector_file_is_disabled(files):
    config = AppConfig(mode="demo", calibration=CalibrationFiles(str(files[0]), None, intrinsics_file=None))
    _, output = load_demo_calibration(config)
    frame = np.zeros((720, 1280, 3), np.uint8)
    assert output(frame) is frame


def test_missing_board_calibration(tmp_path):
    with pytest.raises(DemoSetupError, match="no calibration"):
        load_demo_calibration(
            config_for(tmp_path / "nope.json", tmp_path / "nope2.json")
        )


def test_missing_projector_calibration(files, tmp_path):
    with pytest.raises(DemoSetupError, match="no projector calibration"):
        load_demo_calibration(config_for(files[0], tmp_path / "nope.json"))


def test_corrupt_board_calibration(files):
    files[0].write_text("{not json")
    with pytest.raises(DemoSetupError, match="unusable"):
        load_demo_calibration(config_for(*files))


def test_board_size_must_match_the_configuration(files):
    config = replace(config_for(*files), board=BoardSpec(800, 600))
    with pytest.raises(DemoSetupError, match="board"):
        load_demo_calibration(config)


def test_board_and_projector_files_from_different_calibrations_are_refused(
    files, accepted
):
    other = accepted.board_quad_cam + np.array([30.0, 0.0])
    save_calibration(
        build_calibration(other, accepted.board_spec, accepted.camera_size), files[0]
    )
    with pytest.raises(DemoSetupError, match="same calibration"):
        load_demo_calibration(config_for(*files))


def test_board_calibrated_with_another_lens_correction_is_refused(files, accepted):
    save_calibration(
        build_calibration(
            accepted.board_quad_cam, accepted.board_spec, accepted.camera_size,
            lens="abc123",
        ),
        files[0],
    )
    with pytest.raises(DemoSetupError, match="lens"):
        load_demo_calibration(config_for(*files))

def test_mirrored_camera_is_refused(files):
    config = replace(config_for(*files), camera={"mirror": True})
    with pytest.raises(DemoSetupError, match="mirror"):
        build_demo_pointer(config)
