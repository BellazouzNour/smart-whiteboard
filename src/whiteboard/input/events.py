"""Raw key events, key bindings and the input-source contract (subsystem 05)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class RawKeyEvent:
    key: str | int       # key name or code, as reported by the backend
    pressed: bool        # True = key down
    timestamp: float     # seconds, monotonic clock


@dataclass(frozen=True)
class KeyBindings:
    left_click: str | int = "n"    # dev default; Next button in the final version
    right_click: str | int = "p"   # dev default; Previous button in the final version
    debounce_s: float = 0.15       # minimum delay between two clicks of the same button


class InputSource(Protocol):
    def poll(self) -> list[RawKeyEvent]:
        """Return the events since the last call (non-blocking)."""
        ...

    def close(self) -> None: ...


def normalize_key(key: str | int) -> str:
    """Give every backend the same key vocabulary: a lowercase string.

    110 (cv2.waitKey code of 'n') -> "n";  "N" -> "n";  non-printable code 27 -> "code_27".
    """
    if isinstance(key, int):
        if 32 <= key < 127:
            return chr(key).lower()
        return f"code_{key}"
    return key.lower()