"""Time-aware One Euro low-pass filter."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class OneEuroConfig:
    min_cutoff: float = 1.2
    beta: float = 0.025
    derivative_cutoff: float = 1.0


def _alpha(cutoff: float, dt: float) -> float:
    tau = 1.0 / (2.0 * math.pi * cutoff)
    return 1.0 / (1.0 + tau / dt)


class OneEuroFilter:
    """Filter 2D samples with speed-adaptive smoothing."""

    def __init__(self, config: OneEuroConfig | None = None) -> None:
        self.config = config or OneEuroConfig()
        self.reset()

    def reset(self) -> None:
        self._value: np.ndarray | None = None
        self._derivative = np.zeros(2)
        self._time: float | None = None

    def update(
        self, value: tuple[float, float], timestamp: float
    ) -> tuple[float, float]:
        x = np.asarray(value, dtype=float)
        if x.shape != (2,) or not np.isfinite(x).all():
            raise ValueError("Filter input must be a finite 2D point")
        if self._value is None or self._time is None or timestamp <= self._time:
            self._value = x.copy()
            self._time = timestamp
            self._derivative[:] = 0
            return float(x[0]), float(x[1])
        dt = max(1e-4, timestamp - self._time)
        derivative = (x - self._value) / dt
        a_d = _alpha(self.config.derivative_cutoff, dt)
        self._derivative = a_d * derivative + (1 - a_d) * self._derivative
        cutoff = self.config.min_cutoff + self.config.beta * float(
            np.linalg.norm(self._derivative)
        )
        a = _alpha(cutoff, dt)
        self._value = a * x + (1 - a) * self._value
        self._time = timestamp
        return float(self._value[0]), float(self._value[1])
