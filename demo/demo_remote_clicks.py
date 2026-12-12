"""Manual check of the remote: press its buttons (any window can have the focus), Esc quits.

Usage: python demo/demo_remote_clicks.py <left_key_name> <right_key_name>
Example: python demo/demo_remote_clicks.py page_down page_up
"""
import sys
import time

from whiteboard.common.types import PointerSample
from whiteboard.input import ClickGenerator, GlobalKeyListener, KeyBindings


def main() -> None:
    left, right = (sys.argv[1], sys.argv[2]) if len(sys.argv) == 3 else ("page_down", "page_up")
    listener = GlobalKeyListener()
    generator = ClickGenerator(KeyBindings(left_click=left, right_click=right))
    pointer = PointerSample(time.monotonic(), True, None, (320.0, 180.0), 1.0)
    print(f"Left click = {left!r}, right click = {right!r}. Esc quits.")
    try:
        while True:
            for event in listener.poll():
                if event.pressed and event.key == "esc":
                    return
                click = generator.translate(event, pointer)
                if click:
                    print(click)
            time.sleep(0.01)
    finally:
        listener.close()


if __name__ == "__main__":
    main()