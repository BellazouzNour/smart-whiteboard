"""Vector icons of the desktop, drawn with a few shapes (no image files).

``cv2.line``, ``cv2.circle``, ``cv2.ellipse`` and ``cv2.fillPoly`` are used only to draw these
icons (anti-aliased strokes): there are no pixels to compute by hand for a handful of shapes.
"""

from __future__ import annotations

import cv2
import numpy as np
from numpy.typing import NDArray

AA = cv2.LINE_AA


def _poly(
    frame: NDArray[np.uint8], points: list[tuple[int, int]], color: tuple[int, int, int]
) -> None:
    cv2.fillPoly(frame, [np.array(points, dtype=np.int32)], color, AA)


def draw_icon(frame: NDArray[np.uint8], name: str, cx: int, cy: int, s: float) -> None:
    """Draw the icon ``name`` centered on (cx, cy); ``s`` is the scale (1.0 = 1280 x 720 board)."""

    def p(dx: float, dy: float) -> tuple[int, int]:
        return cx + round(dx * s), cy + round(dy * s)

    def r(v: float) -> int:
        return max(1, round(v * s))

    if name == "draw":  # painter's palette
        cv2.ellipse(frame, (cx, cy), (r(42), r(34)), 0, 0, 360, (225, 225, 225), -1, AA)
        for dx, dy, color in (
            (-18, -8, (70, 70, 235)),
            (0, -18, (60, 220, 240)),
            (18, -8, (90, 190, 90)),
            (-14, 12, (235, 150, 60)),
        ):
            cv2.circle(frame, p(dx, dy), r(8), color, -1, AA)
        cv2.circle(frame, p(22, 14), r(9), (52, 36, 24), -1, AA)
    elif name == "images":  # photo
        cv2.rectangle(frame, p(-44, -34), p(44, 34), (240, 240, 240), -1, AA)
        cv2.rectangle(frame, p(-38, -28), p(38, 28), (200, 150, 70), -1, AA)
        _poly(
            frame,
            [p(-38, 28), p(-12, -6), p(8, 16), p(20, 2), p(38, 28)],
            (90, 160, 90),
        )
        cv2.circle(frame, p(22, -14), r(7), (60, 220, 240), -1, AA)
    elif name == "lesson":  # open book
        _poly(frame, [p(-44, -26), p(0, -18), p(0, 34), p(-44, 26)], (235, 235, 235))
        _poly(frame, [p(44, -26), p(0, -18), p(0, 34), p(44, 26)], (215, 215, 215))
        for k in range(3):
            cv2.line(
                frame,
                p(-36, -12 + k * 12),
                p(-8, -8 + k * 12),
                (150, 120, 80),
                r(2),
                AA,
            )
            cv2.line(
                frame, p(8, -8 + k * 12), p(36, -12 + k * 12), (150, 120, 80), r(2), AA
            )
        cv2.line(frame, p(0, -18), p(0, 34), (150, 120, 80), r(2), AA)
    elif name == "settings":  # gear
        for k in range(8):
            a = k * np.pi / 4
            cv2.line(
                frame,
                p(26 * np.cos(a), 26 * np.sin(a)),
                p(42 * np.cos(a), 42 * np.sin(a)),
                (210, 210, 210),
                r(11),
                AA,
            )
        cv2.circle(frame, (cx, cy), r(30), (210, 210, 210), -1, AA)
        cv2.circle(frame, (cx, cy), r(12), (52, 36, 24), -1, AA)
    elif name == "documents":  # folder
        _poly(
            frame,
            [p(-44, -28), p(-12, -28), p(-4, -18), p(44, -18), p(44, 32), p(-44, 32)],
            (80, 190, 240),
        )
        cv2.rectangle(frame, p(-44, -10), p(44, 32), (110, 215, 255), -1, AA)
    elif name == "trash":  # bin
        _poly(frame, [p(-30, -14), p(30, -14), p(24, 40), p(-24, 40)], (200, 200, 200))
        cv2.rectangle(frame, p(-38, -26), p(38, -16), (225, 225, 225), -1, AA)
        cv2.rectangle(frame, p(-10, -34), p(10, -26), (225, 225, 225), -1, AA)
        for dx in (-12, 0, 12):
            cv2.line(frame, p(dx, -6), p(dx, 32), (150, 150, 150), r(3), AA)
    else:
        raise ValueError(f"unknown icon: {name!r}")


def draw_arrow(
    frame: NDArray[np.uint8],
    cx: int,
    cy: int,
    size: int,
    direction: str,
    color: tuple[int, int, int],
) -> None:
    """A small filled triangle pointing ``"left"`` or ``"right"`` (used by Previous / Next)."""
    d = size if direction == "right" else -size
    _poly(
        frame, [(cx + d, cy), (cx - d // 2, cy - size), (cx - d // 2, cy + size)], color
    )
