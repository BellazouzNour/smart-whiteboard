"""Manual check: press n / p in the window, clicks are printed. q quits."""
import time

import cv2
import numpy as np

from whiteboard.common.types import PointerSample
from whiteboard.input import ClickGenerator, WindowKeyboardInput


def main() -> None:
    keyboard = WindowKeyboardInput()
    generator = ClickGenerator()
    frame = np.zeros((360, 640, 3), np.uint8)
    cv2.putText(frame, "n = left click, p = right click, q = quit", (20, 180),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
    while True:
        cv2.imshow("keyboard demo", frame)
        code = cv2.waitKey(30)                       # the ONLY waitKey call
        if code & 0xFF == ord("q"):
            break
        keyboard.feed(code)
        fake_pointer = PointerSample(time.monotonic(), True, None, (320.0, 180.0), 1.0)
        for event in keyboard.poll():
            click = generator.translate(event, fake_pointer)
            if click:
                print(click)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()