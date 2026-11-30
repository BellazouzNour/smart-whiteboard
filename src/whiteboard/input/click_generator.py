"""Turn a key event plus the current pointer into a click (subsystem 05)."""
from __future__ import annotations

from whiteboard.common.types import ClickEvent, ClickKind, PointerSample

from .events import KeyBindings, RawKeyEvent, normalize_key

# While a key is held, the OS repeats key-down events and no key-up arrives in between.
# A real auto-repeat never goes silent for this long (measured: 0.5 s before the first repeat,
# then one every 0.03 s), so a longer silence means the key-up was lost: treat it as a new press.
_REPEAT_TIMEOUT_S = 1.5


class ClickGenerator:
    def __init__(self, bindings: KeyBindings | None = None) -> None:
        self._bindings = bindings or KeyBindings()
        # Normalise once, so every comparison later is a plain string comparison.
        self._key_to_kind = {
            normalize_key(self._bindings.left_click): ClickKind.LEFT,
            normalize_key(self._bindings.right_click): ClickKind.RIGHT,
        }
        self._held: set[ClickKind] = set()                # buttons currently down (no key-up yet)
        self._last_down: dict[ClickKind, float] = {}      # time of the last key-down, per button

    def translate(self, event: RawKeyEvent, pointer: PointerSample) -> ClickEvent | None:
        """None if: key not bound, key-up, auto-repeat, bounce, or no pointer position yet."""
        kind = self._key_to_kind.get(normalize_key(event.key))
        if kind is None:
            return None

        if not event.pressed:                 # key-up: the button is free again
            self._held.discard(kind)
            return None

        last_down = self._last_down.get(kind)
        self._last_down[kind] = event.timestamp          # refreshed on EVERY key-down

        # 1. Auto-repeat: the key is still held (no key-up since the last key-down).
        if (kind in self._held and last_down is not None
                and event.timestamp - last_down < _REPEAT_TIMEOUT_S):
            return None
        self._held.add(kind)

        # 2. Bounce: two key-downs of the same button closer than debounce_s.
        if last_down is not None and event.timestamp - last_down < self._bindings.debounce_s:
            return None

        # 3. The hand was never seen: nowhere to click.
        if pointer.board_xy is None:
            return None

        return ClickEvent(kind=kind, board_xy=pointer.board_xy, timestamp=event.timestamp)