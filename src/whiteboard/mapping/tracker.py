"""Convert detections into stable PointerSample objects."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from whiteboard.common.types import BoardSpec, DetectionLike, Point, PointerSample

from .filters import OneEuroConfig, OneEuroFilter
from .mapper import BoardMapper


@dataclass(frozen=True)
class FilterConfig:
    min_cutoff: float = 1.2
    beta: float = 0.025
    derivative_cutoff: float = 1.0
    hold_s: float = 0.18
    max_speed: float = 2600.0  # board units per second
    outlier_confirmations: int = 2
    edge_tolerance: float = 24.0  # board units
    confidence_default: float = 1.0


class PointerTracker:
    """Map, smooth, and manage visibility of a DetectionLike input."""

    def __init__(
        self,
        mapper: BoardMapper | None,
        board: BoardSpec,
        config: FilterConfig | None = None,
    ) -> None:
        self.mapper = mapper
        self.board = board
        self.config = config or FilterConfig()
        if self.config.hold_s < 0 or self.config.max_speed <= 0:
            raise ValueError("Invalid tracker timing/speed configuration")
        self._filter = OneEuroFilter(
            OneEuroConfig(
                self.config.min_cutoff, self.config.beta, self.config.derivative_cutoff
            )
        )
        self.reset()

    def reset(self) -> None:
        self._filter.reset()
        self._last_valid_time: float | None = None
        self._last_board: Point | None = None
        self._last_image: Point | None = None
        self._last_confidence = 0.0
        self._pending: Point | None = None
        self._pending_count = 0

    def _map(self, image_xy: Point) -> Point | None:
        if self.mapper is None:
            return float(image_xy[0]), float(image_xy[1])
        return self.mapper.image_to_board(image_xy)

    def _inside_tolerance(self, p: Point) -> bool:
        m = self.config.edge_tolerance
        return (
            -m <= p[0] <= self.board.width - 1 + m
            and -m <= p[1] <= self.board.height - 1 + m
        )

    def _soft_edge(self, p: Point) -> Point:
        # Only tiny overshoots are brought to the edge; distant points are invalid.
        return (
            float(np.clip(p[0], 0, self.board.width - 1)),
            float(np.clip(p[1], 0, self.board.height - 1)),
        )

    def update(
        self, detection: DetectionLike | None, timestamp: float
    ) -> PointerSample:
        """Consume one frame's detection and return current pointer state."""
        found = bool(detection is not None and getattr(detection, "found", False))
        image_xy = getattr(detection, "pointer_px", None) if found else None
        if image_xy is not None:
            try:
                raw = self._map((float(image_xy[0]), float(image_xy[1])))
            except (TypeError, ValueError, IndexError):
                raw = None
            if (
                raw is not None
                and all(math.isfinite(v) for v in raw)
                and self._inside_tolerance(raw)
            ):
                raw = self._soft_edge(raw)
                if self._last_board is not None and self._last_valid_time is not None:
                    dt = max(1e-3, timestamp - self._last_valid_time)
                    speed = math.dist(raw, self._last_board) / dt
                    if speed > self.config.max_speed:
                        if self._pending is None or math.dist(
                            raw, self._pending
                        ) > self.config.max_speed * max(dt, 1 / 30):
                            self._pending = raw
                            self._pending_count = 1
                        else:
                            self._pending_count += 1
                        if self._pending_count < self.config.outlier_confirmations:
                            return self._held_sample(timestamp)
                        self._filter.reset()
                    self._pending = None
                    self._pending_count = 0
                smoothed = self._filter.update(raw, timestamp)
                self._last_board = smoothed
                self._last_image = (float(image_xy[0]), float(image_xy[1]))
                self._last_valid_time = timestamp
                # HandDetection.confidence is handedness confidence, not fingertip quality.
                self._last_confidence = float(
                    np.clip(
                        getattr(
                            detection, "confidence", self.config.confidence_default
                        ),
                        0,
                        1,
                    )
                )
                return PointerSample(
                    timestamp,
                    True,
                    self._last_image,
                    self._last_board,
                    self._last_confidence,
                )
        return self._held_sample(timestamp)

    def _held_sample(self, timestamp: float) -> PointerSample:
        visible = (
            self._last_valid_time is not None
            and timestamp - self._last_valid_time <= self.config.hold_s
        )
        return PointerSample(
            timestamp,
            bool(visible),
            self._last_image if visible else None,
            self._last_board,
            self._last_confidence if visible else 0.0,
        )
