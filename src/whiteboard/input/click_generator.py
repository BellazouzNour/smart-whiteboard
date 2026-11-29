"""Turn a key event plus the current pointer into a click (subsystem 05)."""
from __future__ import annotations

from whiteboard.common.types import ClickEvent, ClickKind, PointerSample

from .events import KeyBindings, RawKeyEvent, normalize_key


class ClickGenerator:
    def __init__(self, bindings: KeyBindings | None = None) -> None:
        self._bindings = bindings or KeyBindings()
        # Normalise once, so every comparison later is a plain string comparison.
        self._key_to_kind = {
            normalize_key(self._bindings.left_click): ClickKind.LEFT,
            normalize_key(self._bindings.right_click): ClickKind.RIGHT,
        }
        self._last_press: dict[ClickKind, float] = {}   # last bound key-down, per button

    def translate(self, event: RawKeyEvent, pointer: PointerSample) -> ClickEvent | None:
        """None if: key-up, key not bound, debounced, or no pointer position exists yet."""
        if not event.pressed:
            return None

        kind = self._key_to_kind.get(normalize_key(event.key))
        if kind is None:
            return None

        # Debounce. The timer is refreshed on EVERY bound key-down (even ignored ones),
        # so a held key that auto-repeats faster than debounce_s gives a single click.
        last = self._last_press.get(kind)
        too_soon = last is not None and (event.timestamp - last) < self._bindings.debounce_s
        self._last_press[kind] = event.timestamp
        if too_soon:
            return None

        if pointer.board_xy is None:     # the hand was never seen: nowhere to click
            return None

        return ClickEvent(kind=kind, board_xy=pointer.board_xy, timestamp=event.timestamp)