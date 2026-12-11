"""Image viewer with zoom and pan (subsystem 09).

Geometry. The board is ``bw x bh`` pixels. The image is first *fitted* (scaled so that it
fits entirely, keeping its ratio): ``fit = min(bw / iw, bh / ih)``. The zoom multiplies
that: ``scale = fit * zoom`` board pixels per image pixel, with ``zoom`` in [1, max_zoom].

The view is stored as ``origin = (ox, oy)``: the image coordinates of the top-left pixel of
the board. A board point ``b`` shows the image point ``origin + b / scale``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from whiteboard.common.drawing import Color, draw_text
from whiteboard.common.types import BoardSpec

from .resize import METHODS, check_image, sample


@dataclass(frozen=True)
class ViewerConfig:
    zoom_step: float = (
        1.5  # each zoom_in multiplies the zoom by this (zoom_out divides)
    )
    max_zoom: float = 8.0  # relative to the fitted view
    background: Color = (
        250,
        244,
        238,
    )  # BGR, light: shown around the image and when nothing is loaded
    method: str = "bilinear"  # "nearest" | "bilinear"

    def __post_init__(self) -> None:
        if self.zoom_step <= 1.0:
            raise ValueError(f"zoom_step must be > 1, got {self.zoom_step}")
        if self.max_zoom < 1.0:
            raise ValueError(f"max_zoom must be >= 1, got {self.max_zoom}")
        if self.method not in METHODS:
            raise ValueError(f"method must be one of {METHODS}, got {self.method!r}")


class ImageViewer:
    """Show one image on the board, with zoom in/out around a point, pan, and reset."""

    def __init__(self, board: BoardSpec, config: ViewerConfig | None = None) -> None:
        self.board = board
        self.config = config or ViewerConfig()
        self._image: NDArray[np.uint8] | None = None
        self._zoom = 1.0
        self._origin = (0.0, 0.0)
        self._cache: NDArray[np.uint8] | None = (
            None  # last rendered frame, until the view changes
        )

    # ------------------------------------------------------------------ loading
    def load(self, path: str) -> None:
        """Load an image file (PNG, JPEG...) and show it fitted to the board.

        Decoding file formats is done by ``cv2.imread`` (writing a PNG/JPEG decoder is out
        of scope). Raises ``FileNotFoundError`` if the file is missing or not an image.
        """
        if not Path(path).is_file():
            raise FileNotFoundError(f"image file not found: {path}")
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)  # BGR uint8, alpha dropped
        if image is None:
            raise FileNotFoundError(f"cannot decode {path} as an image")
        self.set_image(image)

    def set_image(self, image: NDArray[np.uint8]) -> None:
        """Show an image that is already in memory ((H, W, 3) uint8, BGR)."""
        check_image(image)
        self._image = image
        self.reset_view()

    @property
    def has_image(self) -> bool:
        return self._image is not None

    # ------------------------------------------------------------------ view state
    @property
    def zoom(self) -> float:
        """Current zoom, 1.0 = fitted to the board."""
        return self._zoom

    @property
    def scale(self) -> float:
        """Board pixels per image pixel (0 if no image is loaded)."""
        if self._image is None:
            return 0.0
        ih, iw = self._image.shape[:2]
        return min(self.board.width / iw, self.board.height / ih) * self._zoom

    def image_xy_at(self, board_xy: tuple[float, float]) -> tuple[float, float] | None:
        """Image coordinates shown at a board point, or None if there is no image."""
        if self._image is None:
            return None
        s = self.scale
        return (self._origin[0] + board_xy[0] / s, self._origin[1] + board_xy[1] / s)

    def _clamp(self) -> None:
        """Keep the view inside the image; center the image along an axis where it is smaller."""
        assert self._image is not None
        ih, iw = self._image.shape[:2]
        s = self.scale
        ox, oy = self._origin
        view_w, view_h = (
            self.board.width / s,
            self.board.height / s,
        )  # visible size, image pixels
        ox = (iw - view_w) / 2 if view_w >= iw else min(max(ox, 0.0), iw - view_w)
        oy = (ih - view_h) / 2 if view_h >= ih else min(max(oy, 0.0), ih - view_h)
        self._origin = (ox, oy)
        self._cache = None

    def _zoom_to(self, new_zoom: float, center: tuple[float, float] | None) -> None:
        """Change the zoom, keeping the image point under ``center`` (board coordinates) fixed."""
        if self._image is None:
            return
        new_zoom = min(max(new_zoom, 1.0), self.config.max_zoom)
        if new_zoom == self._zoom:
            return
        bx, by = (
            center
            if center is not None
            else (self.board.width / 2, self.board.height / 2)
        )
        bx = min(
            max(bx, 0.0), float(self.board.width)
        )  # a center outside the board is clamped
        by = min(max(by, 0.0), float(self.board.height))
        px, py = self.image_xy_at((bx, by))  # type: ignore[misc]  # image point to keep fixed
        self._zoom = new_zoom
        s = self.scale
        self._origin = (px - bx / s, py - by / s)
        self._clamp()

    def zoom_in(self, center: tuple[float, float] | None = None) -> None:
        """Zoom in by ``zoom_step`` around ``center`` (board coordinates, default: board center)."""
        self._zoom_to(self._zoom * self.config.zoom_step, center)

    def zoom_out(self, center: tuple[float, float] | None = None) -> None:
        """Zoom out by ``zoom_step`` around ``center``; never below the fitted view."""
        self._zoom_to(self._zoom / self.config.zoom_step, center)

    def pan(self, dx: float, dy: float) -> None:
        """Drag the image by (dx, dy) board pixels (the content follows the pointer)."""
        if self._image is None:
            return
        s = self.scale
        self._origin = (self._origin[0] - dx / s, self._origin[1] - dy / s)
        self._clamp()

    def reset_view(self) -> None:
        """Back to the original view: fitted to the board and centered."""
        self._zoom = 1.0
        self._origin = (0.0, 0.0)
        if self._image is not None:
            self._clamp()
        self._cache = None

    # ------------------------------------------------------------------ rendering
    def render(self) -> NDArray[np.uint8]:
        """Return the board image ``(board.height, board.width, 3)`` for the current view.

        The result is cached until the view changes, so calling this every frame is cheap.
        The returned array must be treated as read-only (it is the cache itself).
        """
        if self._cache is not None:
            return self._cache
        bw, bh = self.board.width, self.board.height
        frame = np.empty((bh, bw, 3), dtype=np.uint8)
        frame[:] = self.config.background
        if self._image is None:
            draw_text(
                frame,
                "No image loaded",
                (bw // 2, bh // 2),
                1.2,
                (135, 110, 95),
                2,
                "center",
            )
        else:
            ih, iw = self._image.shape[:2]
            s = self.scale
            ox, oy = self._origin
            # Source position seen by the center of each board column / row.
            xs = ox + (np.arange(bw, dtype=np.float32) + 0.5) / s
            ys = oy + (np.arange(bh, dtype=np.float32) + 0.5) / s
            cols = np.flatnonzero(
                (xs >= 0) & (xs <= iw)
            )  # columns that fall on the image
            rows = np.flatnonzero((ys >= 0) & (ys <= ih))  # (the rest stays background)
            if cols.size and rows.size:
                c0, c1, r0, r1 = cols[0], cols[-1] + 1, rows[0], rows[-1] + 1
                # Pixel-center convention: source pixel k is centered at k + 0.5.
                frame[r0:r1, c0:c1] = sample(
                    self._image, xs[c0:c1] - 0.5, ys[r0:r1] - 0.5, self.config.method
                )
        self._cache = frame
        return frame
