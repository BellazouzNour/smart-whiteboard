"""app subsystem: configuration, main loop, dev and demo modes (see docs/subsystems/10_app.md)."""

from .application import Application, build_sources, main
from .camera_pointer import CameraPointerSource
from .config import AppConfig, CalibrationFiles, load_config
from .pointer import DemoSetupError, MousePointerSource, PointerSource, Sources
from .workspace import Workspace

__all__ = [
    "AppConfig",
    "Application",
    "CalibrationFiles",
    "CameraPointerSource",
    "DemoSetupError",
    "MousePointerSource",
    "PointerSource",
    "Sources",
    "Workspace",
    "build_sources",
    "load_config",
    "main",
]