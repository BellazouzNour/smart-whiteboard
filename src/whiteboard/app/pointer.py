"""Contract of a pointer source (subsystem 10).

In the interface the pointer is the mouse (dev) or camera -> hand tracking -> mapping (demo).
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