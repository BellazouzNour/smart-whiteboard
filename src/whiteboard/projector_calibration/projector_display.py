"""Projector output: a borderless full-screen window placed on the projector screen.

The calibration only needs "something that can show an image": the AutoCalibrator
talks to the small ProjectorDisplay protocol, so tests can replace this window by a
simulated projector.
"""

from __future__ import annotations

from typing import Protocol

import cv2
import numpy as np


class ProjectorDisplay(Protocol):
    def show(self, image_bgr: np.ndarray) -> None: ...

    def close(self) -> None: ...


class ProjectorWindow:
    """OpenCV window moved to the projector screen, then switched to full screen.

    size    : (width, height) of the images we send. The calibration is relative to
              THIS image, so if the operating system scales it to the real projector
              resolution, the mapping stays valid.
    origin  : top-left corner of the projector screen in the desktop coordinates,
              e.g. (1920, 0) if the projector is to the right of a 1920-pixel laptop screen.
    """

    def __init__(
        self,
        size: tuple[int, int] = (1280, 720),
        origin: tuple[int, int] = (0, 0),
        fullscreen: bool = True,
        name: str = "projector",
    ) -> None:
        self.size, self.name = size, name
        # FREERATIO: the window may take ANY aspect ratio, so the 1280x720 image we send is
        # stretched to the real projector screen (4:3, 16:10...) exactly like the Qt
        # application stretches the interface.
        cv2.namedWindow(name, cv2.WINDOW_NORMAL | cv2.WINDOW_FREERATIO)
        cv2.setWindowProperty(name, cv2.WND_PROP_ASPECT_RATIO, cv2.WINDOW_FREERATIO)
        cv2.moveWindow(name, int(origin[0]), int(origin[1]))  # move BEFORE full screen
        if fullscreen:
            cv2.setWindowProperty(name, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        else:
            cv2.resizeWindow(name, size[0], size[1])

    def show(self, image_bgr: np.ndarray) -> None:
        """Display one image (and let the window system repaint)."""
        if (image_bgr.shape[1], image_bgr.shape[0]) != tuple(self.size):
            image_bgr = cv2.resize(image_bgr, tuple(self.size))
        cv2.imshow(self.name, image_bgr)
        cv2.waitKey(1)

    def close(self) -> None:
        cv2.destroyWindow(self.name)
