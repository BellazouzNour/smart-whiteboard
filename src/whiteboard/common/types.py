"""Shared types: the only objects that cross subsystem boundaries.

Rule: this module imports nothing from the other whiteboard packages.
Changing anything here requires the whole team's agreement (see CONTRIBUTING.md).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

# --- Aliases -----------------------------------------------------------------
FloatArray = NDArray[np.floating]
Point = tuple[float, float]  # (x, y)


# --- Geometry ----------------------------------------------------------------
@dataclass(frozen=True)
class BoardSpec:
    """Size of the board coordinate system, in board units (= interface pixels)."""

    width: int = 1280
    height: int = 720

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError(f"BoardSpec must be positive, got {self.width}x{self.height}")


@dataclass(frozen=True)
class Rect:
    """Axis-aligned rectangle: top-left corner (x, y) and size (w, h)."""

    x: int
    y: int
    w: int
    h: int

    def contains(self, xy: Point) -> bool:
        """True if the point is inside. Left/top edges are inside, right/bottom edges are not."""
        px, py = xy
        return self.x <= px < self.x + self.w and self.y <= py < self.y + self.h


# --- Detection (read-only view used by mapping, so 04 never imports 02) -------
class DetectionLike(Protocol):
    @property
    def found(self) -> bool: ...

    @property
    def pointer_px(self) -> Point | None: ...


# --- Pointer -----------------------------------------------------------------
@dataclass(frozen=True)
class PointerSample:
    """State of the pointer at one instant, produced once per loop iteration."""

    timestamp: float          # seconds, monotonic clock
    visible: bool             # False when the hand is not found (after the hold period)
    image_xy: Point | None    # camera pixels (None if not visible)
    board_xy: Point | None    # board units, smoothed; keeps the LAST known position
    confidence: float         # 0..1


# --- Clicks ------------------------------------------------------------------
class ClickKind(Enum):
    LEFT = "left"
    RIGHT = "right"


@dataclass(frozen=True)
class ClickEvent:
    kind: ClickKind
    board_xy: Point           # pointer position when the key was pressed
    timestamp: float
