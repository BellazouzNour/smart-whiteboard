"""Camera acquisition (subsystem 01).

Produces timestamped BGR frames from a webcam or from a recorded video file,
behind one common interface, so the rest of the pipeline never knows the source.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np
from numpy.typing import NDArray

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CameraConfig:
    """Settings requested from the camera (a webcam may refuse some of them)."""

    source: int | str = 0  # device index (webcam) or path to a video file
    width: int = 1280
    height: int = 720
    fps: int = 30
    mirror: bool = False  # flip each frame left-right (selfie view); keep False for calibration and mapping


@dataclass(frozen=True)
class Frame:
    """One image with its metadata. Frozen: nobody can modify it after creation."""

    image: NDArray[np.uint8]  # shape (H, W, 3), BGR (OpenCV order)
    timestamp: float  # seconds, monotonic clock
    index: int  # frame counter, starts at 0


class FrameSource(Protocol):
    """Contract: anything with read() and release() can feed the pipeline.

    OpenCVCamera satisfies it, and so can a fake camera used in tests.
    """

    def read(self) -> Frame | None:  # None = no more frames / camera lost
        ...

    def release(self) -> None: ...


class OpenCVCamera:
    """Webcam or video file read through cv2.VideoCapture."""

    def __init__(self, config: CameraConfig | None = None) -> None:
        self.config = config or CameraConfig()

        # 1. Open the source. VideoCapture takes an int (webcam) or a str (file).
        self._cap = cv2.VideoCapture(self.config.source)
        if not self._cap.isOpened():
            self._cap.release()
            raise RuntimeError(
                f"Cannot open video source: {self.config.source!r}")

        # 2. Ask for a resolution and fps, but only for a webcam: a video file
        #    already has fixed values.
        if isinstance(self.config.source, int):
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.width)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.height)
            self._cap.set(cv2.CAP_PROP_FPS, self.config.fps)

        # 3. Read back what we really got: the device may have refused our request.
        self.actual_size: tuple[int, int] = (
            int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        )
        self.actual_fps: float = float(self._cap.get(cv2.CAP_PROP_FPS))
        log.info(
            "Camera opened: source=%r, requested %dx%d@%d, got %dx%d@%.1f",
            self.config.source, self.config.width, self.config.height, self.config.fps,
            self.actual_size[0], self.actual_size[1], self.actual_fps,
        )

        self._index = 0  # counter of frames delivered so far

    def read(self) -> Frame | None:
        """Return the next frame, or None at the end of a video / if the camera is lost."""
        ok, image = self._cap.read()
        if not ok:
            return None
        if self.config.mirror:
            image = cv2.flip(image, 1)
        frame = Frame(image=image, timestamp=time.monotonic(),
                      index=self._index)
        self._index += 1
        return frame

    def release(self) -> None:
        """Free the device. Always call it when done, otherwise the webcam stays locked."""
        self._cap.release()
