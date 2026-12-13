"""Manual board calibration: the user clicks the 4 corners of the board on a camera image.

This is the safety net of the demo: when the automatic detection fails (low contrast,
bright wall, board without a clear edge), 4 clicks are enough to get the same
camera -> board transform.
"""

from __future__ import annotations

import cv2
import numpy as np
from numpy.typing import NDArray

from whiteboard.common.types import FloatArray

from .geometry import order_corners

WINDOW = "manual corners"
HELP = "click the 4 corners (any order)  |  u: undo  r: reset  Enter: accept  Esc: cancel"


def order_clicked_corners(points: FloatArray) -> FloatArray:
    """4 clicked points (any order) -> TL, TR, BR, BL.

    Raises ValueError if the 4 points do not form a usable quadrilateral
    (three aligned points, two identical points...).
    """
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    if len(pts) != 4:
        raise ValueError(f"need exactly 4 corners, got {len(pts)}")
    quad = order_corners(pts)
    if quad is None:
        raise ValueError("Degenerate corners (aligned or identical points)")
    return quad


def pick_board_corners(
    image_bgr: NDArray[np.uint8], window: str = WINDOW
) -> FloatArray | None:
    """Show `image_bgr`, let the user click 4 corners. Returns (4, 2) TL,TR,BR,BL or None.

    The image is a FROZEN frame: the camera must not move between the click and the
    calibration steps that follow.
    """
    clicks: list[tuple[float, float]] = []

    def on_mouse(event: int, x: int, y: int, _flags: int, _param) -> None:
        if event == cv2.EVENT_LBUTTONDOWN and len(clicks) < 4:
            clicks.append((float(x), float(y)))

    cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(window, on_mouse)
    try:
        while True:
            view = image_bgr.copy()
            for i, (x, y) in enumerate(clicks):
                cv2.drawMarker(view, (int(x), int(y)), (0, 0, 255), cv2.MARKER_CROSS, 30, 2)
                cv2.putText(view, str(i + 1), (int(x) + 8, int(y) - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            if len(clicks) == 4:
                try:
                    quad = order_clicked_corners(np.array(clicks))
                    cv2.polylines(view, [np.round(quad).astype(np.int32).reshape(-1, 1, 2)],
                                  True, (0, 255, 0), 2)
                except ValueError:
                    pass
            cv2.putText(view, HELP, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            cv2.imshow(window, view)
            key = cv2.waitKey(30) & 0xFF
            if key == 27:  # Esc
                return None
            if key == ord("u") and clicks:
                clicks.pop()
            if key == ord("r"):
                clicks.clear()
            if key in (13, 10) and len(clicks) == 4:  # Enter
                try:
                    return order_clicked_corners(np.array(clicks))
                except ValueError:
                    clicks.clear()  # degenerate: start again
    finally:
        cv2.destroyWindow(window)