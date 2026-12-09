"""app subsystem: configuration, main loop, dev tools (see docs/subsystems/10_app.md)."""

from .application import Application, build_sources, main
from .config import AppConfig, load_config
from .pointer import MousePointerSource, PointerSource
from .workspace import Workspace

__all__ = [
    "AppConfig",
    "Application",
    "MousePointerSource",
    "PointerSource",
    "Workspace",
    "build_sources",
    "load_config",
    "main",
]