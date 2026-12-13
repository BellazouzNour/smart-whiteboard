"""Demo mode pointer: camera -> hand tracking -> mapping -> ``PointerSample`` (subsystem 10).

The three stages are built elsewhere (``build_demo_sources``) and injected here, so this class
only does the plumbing and can be tested with a fake camera and a fake detector.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from whiteboard.camera import FrameSource
from whiteboard.common.types import DetectionLike, PointerSample
from whiteboard.mapping import PointerTracker

from .pointer import DemoSetupError


class HandDetector(Protocol):
    """What ``HandTracker`` offers: one image in, one detection out."""

    def track(
        self, frame_bgr: NDArray[np.uint8], timestamp: float
    ) -> DetectionLike: ...

    def close(self) -> None: ...


class CameraPointerSource:
    """One ``sample()`` = one camera frame read, one hand search, one mapped and filtered pointer."""

    def __init__(
        self,
        camera: FrameSource,
        detector: HandDetector,
        tracker: PointerTracker,
        calibrated_size: tuple[int, int] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._camera = camera
        self._detector = detector
        self._tracker = tracker
        self._calibrated_size = (
            calibrated_size  # (width, height) of the camera during calibration
        )
        self._clock = clock
        self._size_checked = False
        self.finished = (
            False  # True when the camera stopped (unplugged, or end of a video file)
        )

    def sample(self) -> PointerSample:
        """Blocks until the next frame: the camera paces the main loop."""
        frame = self._camera.read()
        if frame is None:
            self.finished = True
            return self._tracker.update(None, self._clock())
        if not self._size_checked:
            self._check_size(frame.image)
        detection = self._detector.track(frame.image, frame.timestamp)
        return self._tracker.update(detection, frame.timestamp)

    def _check_size(self, image: Any) -> None:
        """The mapping is only valid at the resolution used during calibration."""
        height, width = image.shape[:2]
        if self._calibrated_size is not None and (width, height) != tuple(
            self._calibrated_size
        ):
            raise DemoSetupError(
                f"the camera delivers {width}x{height} but the calibration was made at "
                f"{self._calibrated_size[0]}x{self._calibrated_size[1]}: "
                "calibrate again (python demo/calibrate_projector.py)"
            )
        self._size_checked = True

    def close(self) -> None:
        self._detector.close()
        self._camera.release()