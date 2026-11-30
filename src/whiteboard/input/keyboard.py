"""Dev-mode input: keys read from the display window (subsystem 05)."""
from __future__ import annotations

import time
from collections.abc import Callable

from .events import RawKeyEvent, normalize_key


class WindowKeyboardInput:
    """Does NOT call cv2.waitKey itself: `app` calls it once per frame and passes the result to feed().

    Why: waitKey also refreshes the window and reads the keyboard. If two parts called it,
    one of them would lose keys.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._queue: list[RawKeyEvent] = []

    def feed(self, code: int) -> None:
        """`code` is the raw value returned by cv2.waitKey (-1 means no key)."""
        if code < 0:
            return
        # waitKey can set high bits on some platforms; keep the low byte only.
        key = normalize_key(code & 0xFF)
        # cv2.waitKey only reports key-down, never key-up, so pressed is always True here.
        self._queue.append(RawKeyEvent(key=key, pressed=True, timestamp=self._clock()))

    def poll(self) -> list[RawKeyEvent]:
        events, self._queue = self._queue, []
        return events

    def close(self) -> None:
        self._queue.clear()