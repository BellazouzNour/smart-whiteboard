"""Tests for the start-up helpers of the application."""

from whiteboard.app import AppConfig


def test_demo_mode_uses_the_remote_keys_and_dev_mode_the_keyboard_keys():
    assert AppConfig().active_bindings.left_click == "n"
    demo = AppConfig(mode="demo")
    assert (demo.active_bindings.left_click, demo.active_bindings.right_click) == (
        "page_down",
        "page_up",
    )


def test_command_line_options_win_over_the_configuration_files():
    from whiteboard.app.application import apply_overrides

    config = apply_overrides(
        AppConfig(), mode="demo", input_backend="keyboard", no_projector=True
    )
    assert config.mode == "demo"
    assert config.resolved_backend == "keyboard"
    assert config.calibration.projector_file is None
    assert apply_overrides(AppConfig()) == AppConfig()


def test_keyboard_backend_builds_window_keys_without_any_hardware():
    from whiteboard.app.application import build_input_source
    from whiteboard.input import WindowKeyboardInput

    source = build_input_source(AppConfig(mode="demo", input_backend="keyboard"))
    assert isinstance(source, WindowKeyboardInput)
