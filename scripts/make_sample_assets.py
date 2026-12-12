"""Generate the sample image used to test the image viewer and its zoom.

Usage (from the repository root):  python scripts/make_sample_assets.py

Writes ``assets/images/sample_diagram.png`` (1600 x 1000). It is a placeholder: replace it,
or add your own pictures to ``assets/images/``, once the lesson topic is chosen.
The image contains big shapes and tiny labels so that zooming in visibly reveals details.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

W, H = 1600, 1000
OUT = Path(__file__).resolve().parents[1] / "assets" / "images" / "sample_diagram.png"
FONT = cv2.FONT_HERSHEY_DUPLEX


def main() -> None:
    # Dark blue to teal gradient background.
    t = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    column = (1 - t) * np.array((70, 40, 25), np.float32) + t * np.array(
        (90, 70, 20), np.float32
    )
    img = np.empty((H, W, 3), dtype=np.uint8)
    img[:] = column.astype(np.uint8)[:, None, :]

    # Fine grid (every 50 px) with stronger lines every 200 px.
    for x in range(0, W, 50):
        cv2.line(
            img,
            (x, 0),
            (x, H),
            (110, 90, 60) if x % 200 else (170, 150, 110),
            1,
            cv2.LINE_AA,
        )
    for y in range(0, H, 50):
        cv2.line(
            img,
            (0, y),
            (W, y),
            (110, 90, 60) if y % 200 else (170, 150, 110),
            1,
            cv2.LINE_AA,
        )

    # Concentric circles in the middle.
    center = (W // 2, H // 2)
    for i, radius in enumerate(range(60, 420, 60)):
        color = (60 + 30 * i, 200 - 20 * i, 255 - 25 * i)
        cv2.circle(img, center, radius, color, 4, cv2.LINE_AA)
    cv2.circle(img, center, 18, (80, 220, 255), -1, cv2.LINE_AA)

    # Title and big labels.
    cv2.putText(
        img, "Sample diagram", (60, 110), FONT, 3.0, (255, 255, 255), 5, cv2.LINE_AA
    )
    cv2.putText(
        img,
        "Zoom in to read the details",
        (64, 170),
        FONT,
        1.3,
        (200, 230, 255),
        2,
        cv2.LINE_AA,
    )

    # Four colored boxes in the corners, each with a small caption (readable only when zoomed).
    boxes = [
        ((120, 260), (60, 90, 230), "A"),
        ((1220, 260), (70, 200, 120), "B"),
        ((120, 700), (230, 160, 60), "C"),
        ((1220, 700), (160, 90, 200), "D"),
    ]
    for (x, y), color, name in boxes:
        cv2.rectangle(img, (x, y), (x + 260, y + 200), color, -1)
        cv2.rectangle(img, (x, y), (x + 260, y + 200), (255, 255, 255), 3)
        cv2.putText(
            img, name, (x + 100, y + 125), FONT, 3.0, (255, 255, 255), 4, cv2.LINE_AA
        )
        cv2.putText(
            img,
            f"detail {name}: tiny text",
            (x + 8, y + 190),
            FONT,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    # Hidden tiny detail near the center.
    cv2.putText(
        img,
        "you found the center",
        (W // 2 - 80, H // 2 + 50),
        FONT,
        0.45,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT), img)
    print(f"saved {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
