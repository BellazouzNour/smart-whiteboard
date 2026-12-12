"""Tests for the configuration loader (no hardware needed)."""

from pathlib import Path

import pytest

from whiteboard.app import AppConfig, load_config
from whiteboard.app.config import config_from_dict
from whiteboard.mapping import FilterConfig


def default_config() -> AppConfig:
    """The versioned defaults only: a developer's config/local.yaml must not change test results."""
    return load_config(local_path="config/no-local-override.yaml")


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_repository_default_file_loads():
    config = default_config()
    assert config.mode == "dev"
    assert (config.board.width, config.board.height) == (1280, 720)
    assert config.bindings.left_click == "n" and config.bindings.right_click == "p"


def test_local_file_overrides_only_what_it_sets(tmp_path):
    default = write(
        tmp_path / "default.yaml", "mode: dev\nboard:\n  width: 800\n  height: 600\n"
    )
    local = write(
        tmp_path / "local.yaml", "board:\n  width: 640\nrender:\n  pointer_radius: 14\n"
    )
    config = load_config(default, local)
    assert (config.board.width, config.board.height) == (640, 600)
    assert config.render.pointer_radius == 14


def test_missing_local_file_is_fine(tmp_path):
    default = write(tmp_path / "default.yaml", "mode: dev\n")
    assert load_config(default, tmp_path / "nope.yaml").mode == "dev"


def test_missing_default_file_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "nope.yaml", tmp_path / "local.yaml")


def test_colors_given_as_lists_become_tuples():
    config = config_from_dict({"render": {"pointer_color": [0, 255, 0]}})
    assert config.render.pointer_color == (0, 255, 0)


def test_remote_keys_come_from_the_input_section():
    config = config_from_dict(
        {"input": {"left_click_key": "page_down", "right_click_key": "page_up"}}
    )
    assert config.bindings.left_click == "page_down"


def test_unknown_key_is_rejected():
    with pytest.raises(ValueError, match="unknown key"):
        config_from_dict({"render": {"pointer_radious": 3}})


def test_invalid_mode_is_rejected():
    with pytest.raises(ValueError):
        AppConfig(mode="party")


def test_remote_and_calibration_sections():
    config = config_from_dict(
        {
            "mode": "demo",
            "input": {
                "remote_left_click_key": "page_up",
                "remote_right_click_key": "page_down",
            },
            "calibration": {"board_file": "x/board.json", "projector_file": None},
            "camera": {"source": 1},
        }
    )
    assert config.active_bindings.left_click == "page_up"
    assert (
        config.calibration.projector_file is None
        and config.calibration.board_file == "x/board.json"
    )
    assert config.camera == {"source": 1}


def test_repository_default_file_has_the_demo_sections():
    config = default_config()
    assert config.remote_bindings.left_click == "page_down"
    assert config.calibration.board_file.endswith("board.json")
    assert (
        config.camera["width"] == 1280 and config.hand_tracker["pointer_landmark"] == 8
    )


def test_input_backend_follows_the_mode_unless_it_is_set():
    assert AppConfig(mode="dev").resolved_backend == "keyboard"
    assert AppConfig(mode="demo").resolved_backend == "remote"
    assert AppConfig(mode="demo", input_backend="keyboard").resolved_backend == "keyboard"
    assert AppConfig(mode="dev", input_backend="remote").resolved_backend == "remote"


def test_click_keys_follow_the_backend_not_the_mode():
    demo_on_keyboard = AppConfig(mode="demo", input_backend="keyboard")
    assert demo_on_keyboard.active_bindings.left_click == "n"
    dev_on_remote = AppConfig(mode="dev", input_backend="remote")
    assert dev_on_remote.active_bindings.left_click == "page_down"


def test_input_backend_is_read_from_the_yaml_and_checked():
    assert config_from_dict({"input": {"backend": "keyboard"}}).input_backend == "keyboard"
    with pytest.raises(ValueError, match="input.backend"):
        AppConfig(input_backend="telepathy")


def test_repository_default_backend_is_auto():
    assert default_config().input_backend == "auto"


def test_tracker_section_sets_the_pointer_smoothing():
    config = config_from_dict({"tracker": {"min_cutoff": 0.5, "beta": 0.012}})
    assert config.tracker.min_cutoff == 0.5 and config.tracker.beta == 0.012
    assert config.tracker.hold_s == FilterConfig().hold_s  # what is not set keeps its default


def test_unknown_tracker_key_is_rejected():
    with pytest.raises(ValueError, match="tracker"):
        config_from_dict({"tracker": {"cutoff": 0.5}})


def test_repository_default_tracker_values_are_the_code_defaults():
    assert default_config().tracker == FilterConfig()