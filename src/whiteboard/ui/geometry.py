"""Small geometry helper for the menu (the shared ``Rect`` lives in ``whiteboard.common.types``)."""

from __future__ import annotations

from whiteboard.common.types import Rect


def expand_rect(rect: Rect, margin: int) -> Rect:
    """Return a bigger rectangle, ``margin`` pixels more on every side.

    Used to make buttons easier to hit when the pointer is a bit shaky.
    """
    return Rect(
        rect.x - margin, rect.y - margin, rect.w + 2 * margin, rect.h + 2 * margin
    )
