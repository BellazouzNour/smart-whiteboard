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
from whiteboard.rendering import RenderConfig

# src/whiteboard/app/config.py -> parents[3] is the repository root.
REPO_ROOT = Path(__file__).resolve().parents[3]
MODES = ("dev", "demo")


@dataclass(frozen=True)
class AppConfig:
    """Everything the application needs to start. ``mode`` is read in ONE place (``application.py``)."""

    mode: str = "dev"  # "dev" = mouse + keyboard | "demo" = camera + remote
    board: BoardSpec = field(default_factory=BoardSpec)
    bindings: KeyBindings = field(default_factory=KeyBindings)
    render: RenderConfig = field(default_factory=RenderConfig)
    frame_delay_ms: int = (
        15  # waitKey delay: also the pause between two loop iterations
    )
    quit_keys: tuple[int, ...] = (ord("q"), 27)  # q or ESC, window keys only

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {self.mode!r}")
        if self.frame_delay_ms < 1:
            raise ValueError(f"frame_delay_ms must be >= 1, got {self.frame_delay_ms}")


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
    extra = {k: raw[k] for k in ("frame_delay_ms",) if k in raw}
    return AppConfig(
        mode=str(raw.get("mode", "dev")),
        board=_build(BoardSpec, dict(raw.get("board", {})), "board"),
        bindings=bindings,
        render=_build(RenderConfig, render_raw, "render"),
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