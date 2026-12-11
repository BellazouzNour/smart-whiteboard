"""Generate the two figures of the Pythagoras lesson (assets/images/pythagore_*.png).

Usage (from the repository root):  python scripts/make_lesson_assets.py

The figures are drawn with code, so they are our own work (no copyright issue) and can be
regenerated or changed. Sizes follow the right triangle with sides 3, 4 and 5.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from whiteboard.common.drawing import draw_text, vertical_gradient

OUT = ROOT / "assets" / "images"
W, H = 1600, 900
BG_TOP, BG_BOTTOM = (255, 252, 250), (252, 240, 228)  # BGR, same light palette as the interface
BLUE, GREEN, ORANGE = (210, 130, 60), (110, 190, 90), (70, 120, 235)  # BGR: AB, AC, BC
WHITE = (255, 255, 255)
DARK = (80, 45, 25)  # BGR, dark navy text on the light background
GREY = (135, 110, 95)  # BGR, secondary text


def canvas() -> np.ndarray:
    return vertical_gradient(W, H, BG_TOP, BG_BOTTOM)


def polygon(
    img: np.ndarray, points: list[tuple[float, float]], fill: tuple, edge: tuple = WHITE
) -> None:
    pts = np.array(points, dtype=np.int32)
    cv2.fillPoly(img, [pts], fill, cv2.LINE_AA)
    cv2.polylines(img, [pts], True, edge, 3, cv2.LINE_AA)


def triangle_figure() -> np.ndarray:
    """Right triangle ABC (right angle at A) with its vertices and sides named."""
    img = canvas()
    u = 130  # one unit in pixels
    a, b, c = (560, 700), (560 + 4 * u, 700), (560, 700 - 3 * u)
    overlay = img.copy()
    cv2.fillPoly(
        overlay, [np.array([a, b, c], dtype=np.int32)], (250, 232, 214), cv2.LINE_AA
    )
    cv2.addWeighted(overlay, 0.6, img, 0.4, 0, img)
    for p, q, color in ((a, b, BLUE), (a, c, GREEN), (b, c, ORANGE)):
        cv2.line(img, p, q, color, 9, cv2.LINE_AA)
    cv2.rectangle(
        img, (a[0], a[1] - 46), (a[0] + 46, a[1]), DARK, 3, cv2.LINE_AA
    )  # right angle mark
    for name, (x, y), dx, dy in (
        ("A", a, -70, 15),
        ("B", b, 25, 15),
        ("C", c, -25, -75),
    ):
        draw_text(img, name, (x + dx, y + dy), 2.0, DARK, 3)
    draw_text(img, "angle droit en A", (a[0] - 430, a[1] - 135), 1.1, DARK, 2)
    cv2.arrowedLine(
        img,
        (a[0] - 200, a[1] - 60),
        (a[0] - 52, a[1] - 30),
        DARK,
        2,
        cv2.LINE_AA,
        tipLength=0.15,
    )
    draw_text(img, "côté AB", ((a[0] + b[0]) // 2, a[1] + 60), 1.2, BLUE, 2, "center")
    draw_text(img, "côté AC", (a[0] - 140, (a[1] + c[1]) // 2), 1.2, GREEN, 2, "center")
    mid = ((b[0] + c[0]) // 2, (b[1] + c[1]) // 2)
    draw_text(
        img, "hypoténuse BC", (mid[0] + 210, mid[1] - 20), 1.2, ORANGE, 2, "center"
    )
    draw_text(
        img,
        "Les deux côtés de l'angle droit : AB et AC",
        (60, 115),
        1.0,
        GREY,
        2,
    )
    return img


def squares_figure() -> np.ndarray:
    """The three squares built on the sides of the 3-4-5 triangle."""
    img = canvas()
    u = 60
    x0, y0 = 600, 530  # position of the right angle A
    a, b, c = (x0, y0), (x0 + 4 * u, y0), (x0, y0 - 3 * u)
    normal = (3 * u, -4 * u)  # perpendicular to BC, pointing away from A, of length 5u
    sq_bc = [
        b,
        c,
        (c[0] + normal[0], c[1] + normal[1]),
        (b[0] + normal[0], b[1] + normal[1]),
    ]
    sq_ab = [(x0, y0), (x0 + 4 * u, y0), (x0 + 4 * u, y0 + 4 * u), (x0, y0 + 4 * u)]
    sq_ac = [(x0 - 3 * u, y0 - 3 * u), (x0, y0 - 3 * u), (x0, y0), (x0 - 3 * u, y0)]
    polygon(img, sq_bc, ORANGE)
    polygon(img, sq_ab, BLUE)
    polygon(img, sq_ac, GREEN)
    for k in range(1, 4):  # unit grid inside the two squares on the right-angle sides
        cv2.line(img, (x0 + k * u, y0), (x0 + k * u, y0 + 4 * u), WHITE, 1, cv2.LINE_AA)
    for k in range(1, 4):
        cv2.line(img, (x0, y0 + k * u), (x0 + 4 * u, y0 + k * u), WHITE, 1, cv2.LINE_AA)
    for k in range(1, 3):
        cv2.line(
            img,
            (x0 - 3 * u, y0 - 3 * u + k * u),
            (x0, y0 - 3 * u + k * u),
            WHITE,
            1,
            cv2.LINE_AA,
        )
        cv2.line(
            img,
            (x0 - 3 * u + k * u, y0 - 3 * u),
            (x0 - 3 * u + k * u, y0),
            WHITE,
            1,
            cv2.LINE_AA,
        )
    polygon(img, [a, b, c], (250, 235, 220))  # the triangle, on top
    for name, (x, y), dx, dy in (
        ("A", a, 10, -45),
        ("B", b, 12, 8),
        ("C", c, -50, -40),
    ):
        draw_text(img, name, (x + dx, y + dy), 1.3, DARK, 2)
    draw_text(
        img, "3² = 9", (x0 - 3 * u // 2, y0 - 3 * u // 2), 1.2, WHITE, 2, "center"
    )
    draw_text(img, "4² = 16", (x0 + 2 * u, y0 + 2 * u), 1.4, WHITE, 2, "center")
    centre = (sum(p[0] for p in sq_bc) // 4, sum(p[1] for p in sq_bc) // 4)
    draw_text(img, "5² = 25", centre, 1.5, WHITE, 2, "center")
    draw_text(img, "Les aires :", (1140, 280), 1.3, GREY, 2)
    draw_text(img, "9 + 16 = 25", (1140, 360), 1.8, DARK, 3)
    draw_text(img, "3² + 4² = 5²", (1140, 450), 1.8, DARK, 3)
    draw_text(
        img, "Le grand carré a la même aire", (1140, 560), 1.0, GREY, 2
    )
    draw_text(
        img, "que les deux autres ensemble.", (1140, 600), 1.0, GREY, 2
    )
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, img in (
        ("pythagore_triangle.png", triangle_figure()),
        ("pythagore_carres.png", squares_figure()),
    ):
        cv2.imwrite(str(OUT / name), img)
        print(f"saved {OUT / name} ({(OUT / name).stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
