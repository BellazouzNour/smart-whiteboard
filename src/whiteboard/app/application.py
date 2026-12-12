"""Start-up helpers of the application (subsystem 10): key source and command line options."""

from __future__ import annotations

from dataclasses import replace

from whiteboard.input import InputSource, WindowKeyboardInput

from .config import AppConfig
from .pointer import DemoSetupError


def build_input_source(config: AppConfig) -> InputSource:
    """Who gives the click events: two keys of the window, or the presentation remote."""
    if config.resolved_backend == "keyboard":
        return WindowKeyboardInput()
    try:
        from whiteboard.input import GlobalKeyListener

        return GlobalKeyListener()
    except Exception as exc:  # pynput missing, or no keyboard backend (e.g. no display)
        raise DemoSetupError(
            f"cannot listen to the remote keys: {exc} (to test without the remote: --input keyboard)"
        ) from exc


def apply_overrides(
    config: AppConfig,
    *,
    mode: str | None = None,
    input_backend: str | None = None,
    no_projector: bool = False,
) -> AppConfig:
    """Command line options win over the configuration files."""
    if mode:
        config = replace(config, mode=mode)
    if input_backend:
        config = replace(config, input_backend=input_backend)
    if no_projector:
        config = replace(
            config, calibration=replace(config.calibration, projector_file=None)
        )
    return config
