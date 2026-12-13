"""Application configuration: YAML files -> ``AppConfig`` (subsystem 10).

``config/default.yaml`` is versioned and shared. ``config/local.yaml`` (git-ignored) overrides
only what a machine needs (camera index, projector monitor, remote keys...).
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

import yaml

from whiteboard.common.types import BoardSpec
from whiteboard.input import KeyBindings
from whiteboard.mapping import FilterConfig

# src/whiteboard/app/config.py -> parents[3] is the repository root.
REPO_ROOT = Path(__file__).resolve().parents[3]
MODES = ("dev", "demo")
INPUT_BACKENDS = ("auto", "keyboard", "remote")


@dataclass(frozen=True)
class RenderConfig:
    """Section ``render`` of the YAML. The interface uses ``monitor_index`` (projector screen)."""

    window_name: str = "Smart Whiteboard"
    fullscreen: bool = False
    monitor_index: int = 0
    pointer_radius: int = 10
    pointer_color: tuple[int, int, int] = (40, 40, 220)  # BGR
    background: tuple[int, int, int] = (250, 248, 245)
    show_debug: bool = False


@dataclass(frozen=True)
class CalibrationFiles:
    """Where the calibrations written by ``demo/calibrate_projector.py`` are read (demo mode)."""

    board_file: str = (
        "data/calibration/board.json"  # camera -> board (used by the pointer)
    )
    projector_file: str | None = (
        "data/calibration/projector.json"  # pre-warp; None = no pre-warp
    )
    wall_mode: bool = False  # True: the work area is the whole projection (no board detection)
    intrinsics_file: str | None = (
        "data/calibration/camera.json"  # lens calibration (chessboard); None or missing = no correction
    )


@dataclass(frozen=True)
class AppConfig:
    """Everything the application needs to start. ``mode`` is read in ONE place (``qt_app.py``)."""

    mode: str = "dev"  # "dev" = mouse + keyboard | "demo" = camera + remote
    board: BoardSpec = field(default_factory=BoardSpec)
    bindings: KeyBindings = field(default_factory=KeyBindings)
    render: RenderConfig = field(default_factory=RenderConfig)
    # How clicks are made: "keyboard" = two keys of the window, "remote" = the presentation remote
    # (global key listener), "auto" = keyboard in dev mode, remote in demo mode.
    input_backend: str = "auto"
    # Demo mode only. The remote sends Page Down (Next) and Page Up (Previous): docs/remote_keycodes.md
    remote_bindings: KeyBindings = field(
        default_factory=lambda: KeyBindings("page_down", "page_up")
    )
    calibration: CalibrationFiles = field(default_factory=CalibrationFiles)
    tracker: FilterConfig = field(default_factory=FilterConfig)  # pointer smoothing (demo mode)
    # Raw YAML sections, turned into CameraConfig / HandTrackerConfig only in demo mode (the hand
    # tracker imports MediaPipe, which dev mode must not need).
    camera: dict[str, Any] = field(default_factory=dict)
    hand_tracker: dict[str, Any] = field(default_factory=dict)
    frame_delay_ms: int = (
        15  # waitKey delay: also the pause between two loop iterations
    )
    quit_keys: tuple[int, ...] = (ord("q"), 27)  # q or ESC, window keys only

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {self.mode!r}")
        if self.input_backend not in INPUT_BACKENDS:
            raise ValueError(
                f"input.backend must be one of {INPUT_BACKENDS}, got {self.input_backend!r}"
            )        
        if self.frame_delay_ms < 1:
            raise ValueError(f"frame_delay_ms must be >= 1, got {self.frame_delay_ms}")

    @property
    def resolved_backend(self) -> str:
        """"keyboard" or "remote": ``auto`` follows the mode."""
        if self.input_backend != "auto":
            return self.input_backend
        return "keyboard" if self.mode == "dev" else "remote"

    @property
    def active_bindings(self) -> KeyBindings:
        """The two click keys in use: keyboard keys, or the codes sent by the remote."""
        return (
            self.bindings
            if self.resolved_backend == "keyboard"
            else self.remote_bindings
        )


def _resolve(path: str | Path) -> Path:
    """Relative paths are relative to the repository root, so the cwd does not matter."""
    path = Path(path)
    return path if path.is_absolute() else REPO_ROOT / path


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: the top level of a config file must be a mapping")  # noqa: TRY004
    return data


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """``override`` wins; nested mappings are merged key by key instead of replaced."""
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _build(cls: type, data: dict[str, Any], section: str) -> Any:
    """Build a dataclass from a mapping, rejecting unknown keys (a typo must not pass silently)."""
    unknown = set(data) - {f.name for f in fields(cls)}
    if unknown:
        raise ValueError(f"unknown key(s) in '{section}': {sorted(unknown)}")
    return cls(**data)


def config_from_dict(raw: dict[str, Any]) -> AppConfig:
    """Turn the merged YAML mapping into an ``AppConfig`` (sections we do not know yet are ignored)."""
    render_raw = dict(raw.get("render", {}))
    for key in (
        "pointer_color",
        "background",
    ):  # YAML gives lists, RenderConfig wants tuples
        if key in render_raw:
            render_raw[key] = tuple(render_raw[key])

    input_raw = raw.get("input", {})
    bindings = KeyBindings(
        left_click=input_raw.get("left_click_key", KeyBindings.left_click),
        right_click=input_raw.get("right_click_key", KeyBindings.right_click),
        debounce_s=input_raw.get("debounce_s", KeyBindings.debounce_s),
    )
    debounce = input_raw.get("debounce_s", KeyBindings.debounce_s)
    remote_bindings = KeyBindings(
        left_click=input_raw.get("remote_left_click_key", "page_down"),
        right_click=input_raw.get("remote_right_click_key", "page_up"),
        debounce_s=debounce,
    )
    extra = {k: raw[k] for k in ("frame_delay_ms",) if k in raw}
    return AppConfig(
        mode=str(raw.get("mode", "dev")),
        board=_build(BoardSpec, dict(raw.get("board", {})), "board"),
        bindings=bindings,
        render=_build(RenderConfig, render_raw, "render"),
        input_backend=str(input_raw.get("backend", "auto")),
        remote_bindings=remote_bindings,
        calibration=_build(
            CalibrationFiles, dict(raw.get("calibration", {})), "calibration"
        ),
        tracker=_build(FilterConfig, dict(raw.get("tracker", {})), "tracker"),
        camera=dict(raw.get("camera", {})),
        hand_tracker=dict(raw.get("hand_tracker", {})),
        **extra,
    )


def load_config(
    default_path: str | Path = "config/default.yaml",
    local_path: str | Path = "config/local.yaml",
) -> AppConfig:
    """Default file, overridden by the local file if it exists."""
    default_file = _resolve(default_path)
    if not default_file.exists():
        raise FileNotFoundError(f"default configuration not found: {default_file}")
    raw = _deep_merge(_read_yaml(default_file), _read_yaml(_resolve(local_path)))
    return config_from_dict(raw)