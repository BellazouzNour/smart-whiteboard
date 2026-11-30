"""Demo-mode input: global keyboard listener, used for the presentation remote (subsystem 05)."""
from __future__ import annotations

import logging
import queue
import time
from collections.abc import Callable
from typing import Any

from .events import RawKeyEvent, normalize_key

log = logging.getLogger(__name__)


def pynput_key_to_name(key: Any) -> str:
    """Turn a pynput key object into the plain name used in KeyBindings.

    - special keys (pynput.keyboard.Key.page_down, esc, f5...) -> their name: "page_down"
    - keys with a printable character                           -> that character: "n"
    - anything else                                             -> "vk_<virtual key code>"
    Duck-typed on purpose (only getattr), so it can be tested without pynput installed.
    """
    name = getattr(key, "name", None)
    if name:
        return str(name).lower()
    char = getattr(key, "char", None)
    if char:
        return str(char).lower()
    vk = getattr(key, "vk", None)
    if vk is not None:
        return f"vk_{vk}"
    return str(key).lower()


def _default_listener_factory(on_press: Callable, on_release: Callable) -> Any:
    # Imported here, not at the top of the file: importing pynput needs a keyboard backend,
    # and we do not want `import whiteboard.input` to fail on a machine without one (tests, CI).
    from pynput import keyboard

    return keyboard.Listener(on_press=on_press, on_release=on_release)


class GlobalKeyListener:
    """Receives the keys of the WHOLE system, even when the app window has no focus.

    pynput runs the callbacks in its own thread, so events go through a thread-safe queue
    and poll() empties it from the main thread. Keys are observed, never blocked: the key
    still reaches whatever window has the focus.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic,
                 listener_factory: Callable[..., Any] | None = None) -> None:
        self._clock = clock
        self._events: queue.SimpleQueue[RawKeyEvent] = queue.SimpleQueue()
        factory = listener_factory or _default_listener_factory
        self._listener = factory(on_press=self._on_press, on_release=self._on_release)
        self._listener.start()

    def _on_press(self, key: Any) -> None:
        self._push(key, pressed=True)

    def _on_release(self, key: Any) -> None:
        self._push(key, pressed=False)

    def _push(self, key: Any, pressed: bool) -> None:
        try:
            name = normalize_key(pynput_key_to_name(key))
            self._events.put(RawKeyEvent(key=name, pressed=pressed, timestamp=self._clock()))
        except Exception:   # an exception in a pynput callback would silently stop the listener
            log.exception("Ignoring a key event that could not be read: %r", key)

    def poll(self) -> list[RawKeyEvent]:
        events: list[RawKeyEvent] = []
        while True:
            try:
                events.append(self._events.get_nowait())
            except queue.Empty:
                return events

    def close(self) -> None:
        self._listener.stop()