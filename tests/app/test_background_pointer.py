"""Tests for the worker thread that keeps the window responsive (fake sources, no hardware)."""

import threading
import time

import pytest

from whiteboard.app.background_pointer import BackgroundPointerSource
from whiteboard.common.types import PointerSample


def seen(x: float) -> PointerSample:
    return PointerSample(time.monotonic(), True, (1.0, 1.0), (x, 10.0), 1.0)


class FakeSource:
    """A source that can be made to block, to fail, or to stop, like a camera."""

    def __init__(self) -> None:
        self.gate = threading.Event()  # while closed, sample() blocks (a stalled camera)
        self.gate.set()
        self.value = 100.0
        self.error: Exception | None = None
        self.finished = False
        self.closed = False

    def sample(self) -> PointerSample:
        self.gate.wait()
        time.sleep(0.002)  # a real source is not a busy loop
        if self.error is not None:
            raise self.error
        return seen(self.value)

    def close(self) -> None:
        self.closed = True


def wait_until(condition, timeout=2.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.005)
    return False


def test_sample_never_waits_for_a_stalled_source():
    source = FakeSource()
    source.gate.clear()  # the camera stalls from the very start
    background = BackgroundPointerSource(source, join_timeout_s=0.1)
    started = time.perf_counter()
    first = background.sample()
    assert time.perf_counter() - started < 0.05  # returned at once
    assert not first.visible and first.board_xy is None  # nothing seen yet
    source.gate.set()
    background.close()


def test_latest_pointer_is_delivered():
    source = FakeSource()
    background = BackgroundPointerSource(source)
    assert wait_until(lambda: background.sample().visible)
    assert background.sample().board_xy == (100.0, 10.0)
    source.value = 250.0
    assert wait_until(lambda: background.sample().board_xy == (250.0, 10.0))
    background.close()


def test_stalled_stream_hides_the_pointer_but_keeps_the_last_position():
    source = FakeSource()
    background = BackgroundPointerSource(source, stale_after_s=0.05, join_timeout_s=0.1)
    assert wait_until(lambda: background.sample().visible)
    source.gate.clear()  # the stream stalls
    assert wait_until(lambda: not background.sample().visible)
    assert background.sample().board_xy == (100.0, 10.0)  # kept for a click made now
    source.gate.set()
    assert wait_until(lambda: background.sample().visible)  # and it comes back by itself
    background.close()


def test_error_in_the_worker_is_raised_in_the_main_thread():
    source = FakeSource()
    source.error = RuntimeError("camera exploded")
    background = BackgroundPointerSource(source)
    with pytest.raises(RuntimeError, match="camera exploded"):
        assert wait_until(lambda: background.sample() is None, timeout=1.0)
    background.close()


def test_finished_source_stops_the_worker():
    source = FakeSource()
    source.finished = True
    background = BackgroundPointerSource(source)
    assert wait_until(lambda: background.finished)
    background.close()
    assert source.closed


def test_close_stops_the_worker_then_releases_the_source():
    source = FakeSource()
    background = BackgroundPointerSource(source)
    background.close()
    assert source.closed and not background.stuck
    assert not background._thread.is_alive()


def test_close_does_not_touch_the_camera_when_the_worker_is_stuck_in_it():
    source = FakeSource()
    source.gate.clear()
    background = BackgroundPointerSource(source, join_timeout_s=0.1)
    background.close()
    assert background.stuck
    assert not source.closed  # releasing a camera that another thread is reading can crash
    source.gate.set()  # free the thread so the test process ends cleanly