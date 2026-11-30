"""Text drawing for menus, labels and lessons.

Justification: writing a font renderer is out of scope for this project, so we use
``cv2.putText`` and ``cv2.getTextSize`` for text. All other drawing in this package is done
with NumPy.

French text. Depending on the OpenCV version, the font may only know ASCII (older 4.x
versions draw "é" as "?"). We test it character by character: when the font can draw a
character we let it; when it cannot, ``glyphs.py`` draws accents and a few maths signs
itself, and typographic punctuation is replaced by plain ASCII. Anything else stays "?".
"""

from __future__ import annotations

from functools import cache

import cv2
import numpy as np
from numpy.typing import NDArray

from .blit import Color
from .glyphs import ASCII_REPLACEMENTS, advance, can_compose, draw_composed

_FONT = cv2.FONT_HERSHEY_DUPLEX


@cache
def _native(ch: str) -> bool:
    """True if ``cv2.putText`` draws something other than "?" for ``ch`` (checked once, then cached)."""
    if ord(ch) < 127:
        return True

    def render(c: str) -> NDArray[np.uint8]:
        probe = np.zeros((60, 60, 3), dtype=np.uint8)
        cv2.putText(probe, c, (5, 45), _FONT, 1.0, (255, 255, 255), 2, cv2.LINE_8)
        return probe

    return not np.array_equal(render(ch), render("?"))


def _items(text: str) -> list[tuple[str, str]]:
    """Cut ``text`` into ("run", ascii-or-native text) and ("glyph", one composed character)."""
    items: list[tuple[str, str]] = []
    run: list[str] = []
    for ch in text:
        if not _native(ch):
            if ch in ASCII_REPLACEMENTS:
                ch = ASCII_REPLACEMENTS[ch]  # one or more plain ASCII characters
            elif can_compose(ch):
                if run:
                    items.append(("run", "".join(run)))
                    run = []
                items.append(("glyph", ch))
                continue
        run.append(ch)
    if run:
        items.append(("run", "".join(run)))
    return items


def text_size(text: str, scale: float = 1.0, thickness: int = 2) -> tuple[int, int]:
    """Return (width, height) in pixels of ``text`` (height = above the baseline)."""
    items = _items(text)
    if (
        len(items) == 1 and items[0][0] == "run"
    ):  # the usual case: one cv2 call, like before
        (w, h), _baseline = cv2.getTextSize(items[0][1], _FONT, scale, thickness)
        return w, h
    width = 0
    height = cv2.getTextSize("E", _FONT, scale, thickness)[0][1]
    for kind, content in items:
        if kind == "run":
            (w, h), _baseline = cv2.getTextSize(content, _FONT, scale, thickness)
            height = max(height, h)
        else:
            w = advance(content, _FONT, scale, thickness)
        width += w
    return width, height


def draw_text(
    frame: NDArray[np.uint8],
    text: str,
    xy: tuple[int, int],
    scale: float = 1.0,
    color: Color = (255, 255, 255),
    thickness: int = 2,
    anchor: str = "topleft",
) -> None:
    """Draw ``text`` on ``frame``.

    ``anchor`` says what ``xy`` means: ``"topleft"`` (top-left corner of the text box)
    or ``"center"`` (center of the text box), which is handy to center a button label.
    """
    if anchor not in ("topleft", "center"):
        raise ValueError(f"anchor must be 'topleft' or 'center', got {anchor!r}")
    w, h = text_size(text, scale, thickness)
    x, y = round(xy[0]), round(xy[1])
    if anchor == "center":
        x, y = x - w // 2, y - h // 2
    baseline = (
        y + h
    )  # putText expects the bottom-left corner of the text (the baseline)
    for kind, content in _items(text):
        if kind == "run":
            cv2.putText(
                frame,
                content,
                (x, baseline),
                _FONT,
                scale,
                color,
                thickness,
                cv2.LINE_AA,
            )
            x += cv2.getTextSize(content, _FONT, scale, thickness)[0][0]
        else:
            draw_composed(frame, content, x, baseline, _FONT, scale, color, thickness)
            x += advance(content, _FONT, scale, thickness)
