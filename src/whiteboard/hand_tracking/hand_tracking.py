"""Hand tracking (subsystem 02).

Finds the user's hand in a camera image with MediaPipe Hand Landmarker (a trained
model) and returns the position of one landmark, by default the index fingertip,
in camera pixels."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from numpy.typing import NDArray

from whiteboard.common.types import FloatArray, Point


@dataclass(frozen=True)
class HandTrackerConfig:
    """Settings of the tracker (same names as the `hand_tracker:` part of config/default.yaml)."""

    model_path: str = "assets/models/hand_landmarker.task"
    num_hands: int = 1
    min_detection_confidence: float = 0.6
    min_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.5
    pointer_landmark: int = 8  # 8 = index fingertip


@dataclass(frozen=True)
class HandDetection:
    """Result for one frame. Satisfies common.types.DetectionLike (found, pointer_px)."""

    found: bool
    pointer_px: Point | None  # chosen landmark, camera pixels
    landmarks_px: FloatArray | None  # all 21 landmarks, shape (21, 2), camera pixels
    confidence: float  # 0..1


# The answer when no hand is visible. Frozen, so one shared object is safe.
NOT_FOUND = HandDetection(found=False, pointer_px=None, landmarks_px=None, confidence=0.0)


def extract_pointer(landmarks_px: FloatArray, index: int = 8) -> Point:
    """Pick one landmark (x, y) out of the (21, 2) array. Pure function: no MediaPipe needed."""
    x, y = landmarks_px[index]
    return float(x), float(y)


def landmarks_to_pixels(landmarks: list, width: int, height: int) -> FloatArray:
    """Convert MediaPipe landmarks to pixels.

    MediaPipe gives x and y between 0 and 1 (a fraction of the image), so:
    x_pixel = x * width, y_pixel = y * height.
    """
    return np.array([[p.x * width, p.y * height] for p in landmarks], dtype=float)


def result_to_detection(result, width: int, height: int, pointer_landmark: int) -> HandDetection:
    """Turn a MediaPipe result into a HandDetection (or NOT_FOUND if there is no hand)."""
    if not result.hand_landmarks:  # empty list = no hand in the image
        return NOT_FOUND
    landmarks_px = landmarks_to_pixels(result.hand_landmarks[0], width, height)
    pointer = extract_pointer(landmarks_px, pointer_landmark)
    confidence = float(result.handedness[0][0].score)
    return HandDetection(True, pointer, landmarks_px, confidence)


class HandTracker:
    """Wraps the MediaPipe landmarker: one frame in, one HandDetection out."""

    def __init__(self, config: HandTrackerConfig | None = None) -> None:
        self.config = config or HandTrackerConfig()

        if not Path(self.config.model_path).exists():
            raise FileNotFoundError(
                f"Hand model not found: {self.config.model_path}. "
                "Download hand_landmarker.task and put it in assets/models/."
            )

        # Build the landmarker ONCE (slow). VIDEO mode lets MediaPipe reuse the hand
        # position of the previous frame instead of searching the whole image each time.
        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=self.config.model_path),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=self.config.num_hands,
            min_hand_detection_confidence=self.config.min_detection_confidence,
            min_hand_presence_confidence=self.config.min_presence_confidence,
            min_tracking_confidence=self.config.min_tracking_confidence,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._last_ms = -1  # last timestamp given to MediaPipe

    def track(self, frame_bgr: NDArray[np.uint8], timestamp: float) -> HandDetection:
        """Find the hand in one BGR image. Never raises when no hand is visible."""
        # 1. OpenCV images are BGR, MediaPipe wants RGB: reverse the 3 color channels.
        #    (ascontiguousarray: the reversed view must be copied into a normal array.)
        rgb = np.ascontiguousarray(frame_bgr[:, :, ::-1])
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # 2. MediaPipe wants integer milliseconds that strictly increase.
        timestamp_ms = max(int(timestamp * 1000), self._last_ms + 1)
        self._last_ms = timestamp_ms

        # 3. Run the model, then convert its result to pixels.
        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)
        height, width = frame_bgr.shape[:2]  # shape is (height, width, 3)
        return result_to_detection(result, width, height, self.config.pointer_landmark)

    def close(self) -> None:
        """Release the model."""
        self._landmarker.close()