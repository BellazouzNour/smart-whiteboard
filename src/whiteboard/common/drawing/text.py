"""Text drawing for menus and labels.

Justification: writing a font renderer is out of scope for this project, so we use
``cv2.putText`` (Hershey vector font) and ``cv2.getTextSize`` only for text. All other
drawing in this package is done with NumPy.
"""

from __future__ import annotations

import cv2
import numpy as np
from numpy.typing import NDArray

from .blit import Color

_FONT = cv2.FONT_HERSHEY_DUPLEX


def text_size(text: str, scale: float = 1.0, thickness: int = 2) -> tuple[int, int]:
    """Return (width, height) in pixels of ``text`` (height = above the baseline)."""
    (w, h), _baseline = cv2.getTextSize(text, _FONT, scale, thickness)
    return w, h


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
    # putText expects the bottom-left corner of the text (the baseline).
    cv2.putText(frame, text, (x, y + h), _FONT, scale, color, thickness, cv2.LINE_AA)
