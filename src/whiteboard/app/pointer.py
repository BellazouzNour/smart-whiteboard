"""Where the pointer comes from (subsystem 10).

``dev``  : the mouse, read by Qt (``qt_bridge.py``).
``demo`` : camera -> hand tracking -> mapping (``CameraPointerSource``).
"""

from __future__ import annotations

from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.types import PointerSample


class DemoSetupError(RuntimeError):
    """Demo mode cannot start (no calibration, camera busy...). The message says what to do."""


class PointerSource(Protocol):
    def sample(self) -> PointerSample:
        """The pointer at this instant."""
        ...

    def close(self) -> None: ...


def _identity(frame: NDArray[np.uint8]) -> NDArray[np.uint8]:
    return frame
