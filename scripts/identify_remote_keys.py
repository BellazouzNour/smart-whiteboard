"""Print every key event the OS receives, with timestamps.

Press each remote button, hold one for 2 seconds, then press Esc on the keyboard to quit.
Use the output to fill docs/remote_keycodes.md.
"""
from __future__ import annotations

import time

from pynput import keyboard


def describe(key) -> str:
    """Special keys (page_down, f5...) are keyboard.Key members; letters and others are KeyCode."""
    if isinstance(key, keyboard.Key):
        return f"special  name={key.name:<12} vk={getattr(key.value, 'vk', None)}"
    return f"char     char={key.char!r:<8} vk={getattr(key, 'vk', None)}"


def main() -> None:
    start = time.monotonic()

    def stamp() -> str:
        return f"{time.monotonic() - start:8.3f}s"

    def on_press(key):
        print(f"{stamp()}  DOWN  {describe(key)}", flush=True)
        if key == keyboard.Key.esc:
            return False                      # stops the listener

    def on_release(key):
        print(f"{stamp()}  UP    {describe(key)}", flush=True)

    print("Press the remote buttons. Esc (keyboard) quits.")
    print("Also try with another window in front: the listener must still see the keys.")
    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        listener.join()


if __name__ == "__main__":
    main()