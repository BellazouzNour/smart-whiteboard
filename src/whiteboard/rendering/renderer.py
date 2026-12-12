"""Scene composition and window display (subsystem 07)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import cv2
import numpy as np
from numpy.typing import NDArray

from whiteboard.common.drawing import Color, blit, draw_disk, draw_ring, draw_text
from whiteboard.common.types import BoardSpec, Point, PointerSample

log = logging.getLogger(__name__)

LOST_DIM_FACTOR = (
    0.4  # the "pointer lost" ring uses the pointer color at 40 % brightness
)
FPS_SMOOTHING = 0.9  # exponential smoothing of the debug fps value


@dataclass(frozen=True)
class RenderConfig:
    window_name: str = "Smart Whiteboard"
    fullscreen: bool = False
    monitor_index: int = 0  # projector monitor
    pointer_radius: int = 10
    pointer_color: Color = (0, 255, 255)  # BGR (yellow)
    background: Color = (20, 20, 20)  # dark background helps pointer detection
    show_debug: bool = False  # NEW (needs spec update): fps + coordinates


@dataclass
class Scene:
    layers: list[NDArray[np.uint8]] = field(
        default_factory=list
    )  # (H, W, 3) BGR, bottom to top
    overlays: list[Callable[[NDArray[np.uint8]], None]] = field(default_factory=list)


def draw_pointer(
    frame: NDArray[np.uint8], xy: Point, visible: bool, config: RenderConfig
) -> None:
    """Draw the pointer at ``xy`` (board units = frame pixels).

    Visible: a filled disk with a white outline (readable on dark and light content).
    Lost: only a dim ring, so the user sees the last known position but knows it is stale.
    """
    cx, cy = round(xy[0]), round(xy[1])
    r = config.pointer_radius
    if visible:
        draw_ring(frame, cx, cy, r + 3, 2, (255, 255, 255))
        draw_disk(frame, cx, cy, r, config.pointer_color)
    else:
        dim = tuple(int(c * LOST_DIM_FACTOR) for c in config.pointer_color)
        draw_ring(frame, cx, cy, r, 2, dim)  # type: ignore[arg-type]


class Renderer:
    """Compose frames and show them in a window.

    ``compose`` is a pure function of its inputs (no window needed, so it is testable).
    The window is created lazily by ``show``.
    """

    def __init__(self, board: BoardSpec, config: RenderConfig | None = None) -> None:
        self.board = board
        self.config = config or RenderConfig()
        self._window_open = False
        self._mouse_xy: Point | None = None
        self._last_compose: float | None = None
        self._fps = 0.0

    # ------------------------------------------------------------------ composition
    def compose(self, scene: Scene, pointer: PointerSample | None) -> NDArray[np.uint8]:
        """Return the final (height, width, 3) BGR frame of the board.

        Order: background, layers (bottom to top), overlays, pointer, debug text.
        """
        frame = np.empty((self.board.height, self.board.width, 3), dtype=np.uint8)
        frame[:] = self.config.background
        for layer in scene.layers:
            blit(frame, layer, 0, 0)  # clipped if the layer has another size
        for overlay in scene.overlays:
            overlay(frame)
        if pointer is not None and pointer.board_xy is not None:
            draw_pointer(frame, pointer.board_xy, pointer.visible, self.config)
        if self.config.show_debug:
            self._draw_debug(frame, pointer)
        return frame

    def _draw_debug(
        self, frame: NDArray[np.uint8], pointer: PointerSample | None
    ) -> None:
        """Draw fps and pointer coordinates in the top-left corner."""
        now = time.perf_counter()
        if self._last_compose is not None and now > self._last_compose:
            inst = 1.0 / (now - self._last_compose)
            self._fps = (
                inst
                if self._fps == 0.0
                else FPS_SMOOTHING * self._fps + (1 - FPS_SMOOTHING) * inst
            )
        self._last_compose = now
        if pointer is None or pointer.board_xy is None:
            coords = "pointer: none"
        else:
            state = "visible" if pointer.visible else "lost"
            coords = f"pointer: ({pointer.board_xy[0]:.0f}, {pointer.board_xy[1]:.0f}) {state}"
        draw_text(frame, f"fps: {self._fps:.0f}", (10, 10), 0.6, (0, 255, 0), 1)
        draw_text(frame, coords, (10, 34), 0.6, (0, 255, 0), 1)

    # ------------------------------------------------------------------ window
    def _ensure_window(self) -> None:
        if self._window_open:
            return
        cv2.namedWindow(self.config.window_name, cv2.WINDOW_NORMAL)
        cv2.setMouseCallback(self.config.window_name, self._on_mouse)
        self._window_open = True
        self.set_fullscreen(self.config.fullscreen)

    def _on_mouse(self, event: int, x: int, y: int, flags: int, param: object) -> None:
        """Remember the mouse position (board units); used as the pointer in dev mode."""
        self._mouse_xy = (float(x), float(y))

    @property
    def mouse_position(self) -> Point | None:
        """Last mouse position over the window in board units (None before any move)."""
        return self._mouse_xy

    def show(self, frame: NDArray[np.uint8]) -> None:
        """Display a composed frame (opens the window on first call)."""
        expected = (self.board.height, self.board.width, 3)
        if frame.shape != expected:
            raise ValueError(f"frame must have shape {expected}, got {frame.shape}")
        self._ensure_window()
        cv2.imshow(self.config.window_name, frame)

    def poll(self, delay_ms: int = 1) -> int:
        """Let the window refresh and return the pressed key code, or -1 if none.

        OpenCV only redraws the window (and delivers key/mouse events) inside waitKey,
        so the main loop must call this once per iteration. In dev mode the app reads
        its two click keys and the quit key from this return value.
        """
        key = cv2.waitKey(max(1, delay_ms))
        return -1 if key == -1 else key & 0xFF

    def set_fullscreen(self, on: bool) -> None:
        """Switch fullscreen on or off, on the configured monitor when it can be found."""
        self._ensure_window()
        name = self.config.window_name
        if on:
            origin = _monitor_origin(self.config.monitor_index)
            if origin is not None:
                cv2.moveWindow(
                    name, origin[0], origin[1]
                )  # fullscreen happens on that monitor
            cv2.setWindowProperty(name, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        else:
            cv2.setWindowProperty(name, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_NORMAL)

    def close(self) -> None:
        """Destroy the window (safe to call twice)."""
        if self._window_open:
            cv2.destroyWindow(self.config.window_name)
            self._window_open = False


def _monitor_origin(index: int) -> tuple[int, int] | None:
    """Top-left corner of monitor ``index`` in desktop coordinates, or None.

    OpenCV cannot enumerate monitors. We use the optional ``screeninfo`` package when it
    is installed; otherwise fullscreen stays on the monitor where the window opens.
    """
    if index == 0:
        return None
    try:
        from screeninfo import get_monitors  # optional dependency
    except ImportError:
        log.warning(
            "monitor_index=%d ignored: install 'screeninfo' to pick a monitor", index
        )
        return None
    monitors = get_monitors()
    if index >= len(monitors):
        log.warning(
            "monitor_index=%d but only %d monitor(s) found", index, len(monitors)
        )
        return None
    return monitors[index].x, monitors[index].y
