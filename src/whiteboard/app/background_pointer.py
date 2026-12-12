"""Run a blocking pointer source in a worker thread (subsystem 10).

Reading the camera and searching the hand can block for a long time (a stalling DroidCam stream, a
slow machine). If that happens in the main loop, the window stops reacting: ``q`` is not read and
Windows reports the program as "not responding". The worker thread keeps the *latest* pointer, and the
main loop takes it without ever waiting.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import replace

from whiteboard.common.types import PointerSample

from .pointer import PointerSource

log = logging.getLogger(__name__)


class BackgroundPointerSource:
    """Wraps a blocking ``PointerSource``: ``sample()`` returns at once with the latest pointer."""

    def __init__(
        self,
        source: PointerSource,
        clock: Callable[[], float] = time.monotonic,
        stale_after_s: float = 0.5,
        join_timeout_s: float = 3.0,
    ) -> None:
        self._source = source
        self._clock = clock
        self._stale_after_s = stale_after_s
        self._join_timeout_s = join_timeout_s
        self._lock = threading.Lock()
        self._latest = PointerSample(clock(), False, None, None, 0.0)  # nothing seen yet
        self._published_at = clock()
        self._error: BaseException | None = None
        self._stop = threading.Event()
        self.finished = False  # the wrapped source stopped (camera lost, end of a video)
        self.stuck = False  # the worker could not be stopped: the camera is still being read
        self._thread = threading.Thread(target=self._run, name="pointer-worker", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        try:
            while not self._stop.is_set():
                sample = self._source.sample()  # may block: that is why we are in a thread
                with self._lock:
                    self._latest = sample
                    self._published_at = self._clock()
                if getattr(self._source, "finished", False):
                    self.finished = True
                    return
        except BaseException as error:  # noqa: BLE001  # re-raised in the main thread by sample()
            with self._lock:
                self._error = error

    def sample(self) -> PointerSample:
        """The latest pointer. Never blocks. Re-raises an error that happened in the worker."""
        with self._lock:
            if self._error is not None:
                raise self._error
            latest = self._latest
            age = self._clock() - self._published_at
        if latest.visible and age > self._stale_after_s and not self.finished:
            return replace(latest, visible=False)  # the stream stalled: the hand counts as lost
        return latest

    def close(self) -> None:
        """Stop the worker, then release the camera. If the worker is stuck inside the camera read,
        the camera is NOT touched from another thread (that can crash): it is left to the system."""
        self._stop.set()
        self._thread.join(self._join_timeout_s)
        if self._thread.is_alive():
            self.stuck = True
            log.warning("the camera thread does not answer: leaving the camera open")
            return
        self._source.close()