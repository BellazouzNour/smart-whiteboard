"""Tests for the configuration loader (no hardware needed)."""

from pathlib import Path

import pytest

from whiteboard.app import AppConfig, load_config
from whiteboard.app.config import config_from_dict


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_repository_default_file_loads():
    config = load_config()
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