"""Pen definition and presets (subsystem 06)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Pen:
    color_bgr: tuple[int, int, int] = (0, 0, 255)   # BGR order, like OpenCV images: this is red
    thickness: int = 4                              # pixels
    alpha: float = 1.0                              # below 1: see-through (marker)
    erase: bool = False                             # True: eraser


# Colours the menu can select by name (action "pen:<name>").
PEN_PRESETS: dict[str, Pen] = {
    "red": Pen((0, 0, 255), 4),
    "blue": Pen((255, 100, 0), 4),
    "green": Pen((0, 200, 0), 4),
    "white": Pen((255, 255, 255), 4),
}

# Thicknesses the menu can select by name (action "thickness:<name>").
THICKNESS_PRESETS: dict[str, int] = {"thin": 2, "medium": 4, "thick": 10}


# Colours (hex, for the interface) and thicknesses the user can pick.
PALETTE = ["#1B2B44", "#E53935", "#2F6BED", "#2E9E5B", "#F59E0B", "#8B5CF6", "#FACC15", "#EC4899"]
SIZES = [3, 6, 12, 22]