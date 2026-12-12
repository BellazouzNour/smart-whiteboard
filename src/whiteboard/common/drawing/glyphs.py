"""Fallback glyphs for characters the OpenCV font cannot draw (French accents, maths signs).

Older OpenCV versions (4.x) only know ASCII: an "é" is drawn as "?". This module draws such
characters itself, with a few lines and circles, on top of a plain ASCII letter:

* a letter with an accent ("é", "è", "ç", "î"...) is the base letter plus a small mark.
  Unicode already tells us how to split it: ``unicodedata.normalize("NFD", "é")`` gives
  ``"e"`` followed by the combining acute accent;
* a few maths signs are drawn directly: "²", "³", "√", "×", "°".
"""

from __future__ import annotations

import unicodedata
from functools import cache

import cv2
import numpy as np
from numpy.typing import NDArray

from .blit import Color

# Combining marks we know how to draw.
_ACUTE, _GRAVE, _CIRCUMFLEX, _DIAERESIS, _CEDILLA = (
    "\u0301",
    "\u0300",
    "\u0302",
    "\u0308",
    "\u0327",
)
_MARKS = (_ACUTE, _GRAVE, _CIRCUMFLEX, _DIAERESIS, _CEDILLA)

# Characters replaced by plain ASCII when the font cannot draw them.
ASCII_REPLACEMENTS = {
    "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',   # typographic quotes
    "\u2013": "-", "\u2014": "-", "\u2212": "-",                  # dashes and minus sign
    "\u2026": "...", "\u00a0": " ", "\u00ab": "<<", "\u00bb": ">>",
    "\u0153": "oe", "\u0152": "OE",
}  # fmt: skip

SPECIALS = ("\u00b2", "\u00b3", "\u221a", "\u00d7", "\u00b0")  # ² ³ √ × °


def split_accent(ch: str) -> tuple[str, str] | None:
    """Return ``(base letter, combining mark)`` for an accented letter we can draw, else None."""
    parts = unicodedata.normalize("NFD", ch)
    if (
        len(parts) == 2
        and parts[0].isascii()
        and parts[0].isalpha()
        and parts[1] in _MARKS
    ):
        return parts[0], parts[1]
    return None


def can_compose(ch: str) -> bool:
    """True if ``ch`` is a special sign or an accented letter drawn by this module."""
    return ch in SPECIALS or split_accent(ch) is not None


@cache
def _heights(font: int, scale: float, thickness: int) -> tuple[int, int]:
    """(x-height, capital height) of the font in pixels, measured on the drawn letters.

    ``cv2.getTextSize`` gives the same height for every text, so we draw an "x" and an "E"
    on a small black image and measure how high the white pixels go above the baseline.
    """
    margin = 10
    size = int(80 * scale) + 2 * margin
    heights = []
    for letter in ("x", "E"):
        probe = np.zeros((size, size, 3), dtype=np.uint8)
        baseline = size - margin
        cv2.putText(
            probe,
            letter,
            (margin, baseline),
            font,
            scale,
            (255, 255, 255),
            thickness,
            cv2.LINE_8,
        )
        rows = np.flatnonzero(probe.any(axis=(1, 2)))
        heights.append(max(1, baseline - int(rows[0]) + 1) if rows.size else 1)
    return heights[0], heights[1]


def advance(ch: str, font: int, scale: float, thickness: int) -> int:
    """Horizontal space taken by a composed character."""
    _, cap = _heights(font, scale, thickness)
    if ch in ("\u00b2", "\u00b3"):
        return cv2.getTextSize("2", font, scale * 0.62, thickness)[0][0] + 2
    if ch == "\u221a":
        return round(cap * 0.85)
    if ch == "\u00d7":
        return round(cap * 0.8)
    if ch == "\u00b0":
        return round(cap * 0.28) + 4
    base, _mark = split_accent(ch)  # type: ignore[misc]
    return cv2.getTextSize(base, font, scale, thickness)[0][0]


def draw_composed(
    frame: NDArray[np.uint8],
    ch: str,
    x: int,
    baseline: int,
    font: int,
    scale: float,
    color: Color,
    thickness: int,
) -> None:
    """Draw the composed character ``ch`` with its left edge at ``x`` and its baseline at ``baseline``."""
    xh, cap = _heights(font, scale, thickness)
    line = max(1, round(thickness * 0.8))

    def seg(p: tuple[float, float], q: tuple[float, float]) -> None:
        cv2.line(
            frame,
            (round(p[0]), round(p[1])),
            (round(q[0]), round(q[1])),
            color,
            line,
            cv2.LINE_AA,
        )

    if ch in ("\u00b2", "\u00b3"):  # superscript digit: a small "2" or "3" raised
        digit = "2" if ch == "\u00b2" else "3"
        cv2.putText(
            frame,
            digit,
            (x, baseline - round(cap * 0.5)),
            font,
            scale * 0.62,
            color,
            thickness,
            cv2.LINE_AA,
        )
    elif ch == "\u221a":  # radical sign (the bar over the number is not drawn)
        w = cap * 0.85
        seg((x, baseline - cap * 0.4), (x + w * 0.25, baseline - cap * 0.3))
        seg((x + w * 0.25, baseline - cap * 0.3), (x + w * 0.5, baseline))
        seg((x + w * 0.5, baseline), (x + w * 0.85, baseline - cap))
    elif ch == "\u00d7":  # multiplication sign: a small cross in the x-height box
        w, half = cap * 0.8, xh * 0.3
        cx, cy = x + w / 2, baseline - xh / 2
        seg((cx - half, cy - half), (cx + half, cy + half))
        seg((cx - half, cy + half), (cx + half, cy - half))
    elif ch == "\u00b0":  # degree sign: a small ring at the top
        r = max(2, round(cap * 0.14))
        cv2.circle(frame, (x + r + 2, baseline - cap + r), r, color, line, cv2.LINE_AA)
    else:
        _draw_accented(
            frame, ch, x, baseline, font, scale, color, thickness, xh, cap, line
        )


def _draw_accented(
    frame: NDArray[np.uint8],
    ch: str,
    x: int,
    baseline: int,
    font: int,
    scale: float,
    color: Color,
    thickness: int,
    xh: int,
    cap: int,
    line: int,
) -> None:
    """Draw an accented letter: the plain letter, then the mark above (or below for the cedilla)."""
    base, mark = split_accent(ch)  # type: ignore[misc]
    w = cv2.getTextSize(base, font, scale, thickness)[0][0]
    cx = x + w / 2  # the mark is centered on the letter
    if base == "i":  # draw a dotless i, so the dot does not clash with the accent
        cv2.line(
            frame,
            (round(cx), baseline),
            (round(cx), baseline - xh),
            color,
            thickness,
            cv2.LINE_AA,
        )
    else:
        cv2.putText(
            frame, base, (x, baseline), font, scale, color, thickness, cv2.LINE_AA
        )
    unit = max(2.0, cap * 0.14)  # size of the mark
    top = cap if base.isupper() else xh  # height of the letter that the mark must clear
    y = baseline - top - max(2.0, cap * 0.1) - unit * 0.7  # vertical center of the mark

    def seg(p: tuple[float, float], q: tuple[float, float]) -> None:
        cv2.line(
            frame,
            (round(p[0]), round(p[1])),
            (round(q[0]), round(q[1])),
            color,
            line,
            cv2.LINE_AA,
        )

    if mark == _ACUTE:
        seg((cx - unit * 0.5, y + unit * 0.7), (cx + unit * 0.7, y - unit * 0.7))
    elif mark == _GRAVE:
        seg((cx - unit * 0.7, y - unit * 0.7), (cx + unit * 0.5, y + unit * 0.7))
    elif mark == _CIRCUMFLEX:
        seg((cx - unit, y + unit * 0.5), (cx, y - unit * 0.6))
        seg((cx, y - unit * 0.6), (cx + unit, y + unit * 0.5))
    elif mark == _DIAERESIS:
        for dx in (-unit * 0.7, unit * 0.7):
            cv2.circle(
                frame,
                (round(cx + dx), round(y)),
                max(1, round(unit * 0.3)),
                color,
                -1,
                cv2.LINE_AA,
            )
    elif mark == _CEDILLA:
        seg((cx, baseline), (cx, baseline + unit * 0.9))
        seg((cx, baseline + unit * 0.9), (cx - unit * 0.7, baseline + unit * 1.5))
