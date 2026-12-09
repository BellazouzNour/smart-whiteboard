"""Where the pointer comes from (subsystem 10).

``dev``  : the mouse over the window (``MousePointerSource``).
``demo`` : camera -> hand tracking -> mapping (``CameraPointerSource``, added after calibration is merged).
The main loop only knows the ``PointerSource`` contract, so it is identical in both modes.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol

from whiteboard.common.types import BoardSpec, PointerSample
from whiteboard.rendering import Renderer


class PointerSource(Protocol):
    def sample(self) -> PointerSample:
        """The pointer at this instant (called once per loop iteration)."""
        ...

    def close(self) -> None: ...


class MousePointerSource:
    """Dev mode: the pointer is the mouse. Before the first mouse move it sits at the board center."""

    def __init__(
        self,
        renderer: Renderer,
        board: BoardSpec,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._renderer = renderer
        self._board = board
        self._clock = clock
        self._last = (board.width / 2, board.height / 2)

    def sample(self) -> PointerSample:
        xy = self._renderer.mouse_position
        if xy is not None:
            # Keep the pointer on the board even if the mouse leaves the window while dragging.
            self._last = (
                min(max(xy[0], 0.0), self._board.width - 1.0),
                min(max(xy[1], 0.0), self._board.height - 1.0),
            )
        return PointerSample(self._clock(), True, None, self._last, 1.0)

    def close(self) -> None:
        """Nothing to release."""