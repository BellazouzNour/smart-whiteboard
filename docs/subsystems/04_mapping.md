# Subsystem: Mapping and Pointer Tracking

## Responsibility

Convert hand-tracking results from camera pixels to board coordinates and make the pointer stable: smoothing, rejection
of isolated jumps, short memory when the hand disappears, clamping to the board. Produces the `PointerSample` used by
the whole application.

Owner: **Geometry** | Package: `src/whiteboard/mapping/` | Depends on: `calibration`, `common` | Used by: `app`

## Interface

```python
class BoardMapper:
    def __init__(self, calibration: CalibrationResult) -> None: ...
    def image_to_board(self, image_xy) -> tuple[float, float] | None   # None if the point is at infinity
    def board_to_image(self, board_xy) -> tuple[float, float] | None
    def is_inside(self, board_xy, margin: float = 0.0) -> bool

@dataclass(frozen=True)
class FilterConfig:
    min_cutoff: float = 1.2          # Hz, One Euro filter: lower = steadier when the hand is almost still
    beta: float = 0.025              # lower = steadier, but more lag when the hand moves fast
    derivative_cutoff: float = 1.0   # Hz, smoothing of the speed estimate
    hold_s: float = 0.18             # seconds the pointer stays visible after the hand is lost
    max_speed: float = 2600.0        # board units / s; faster jumps need confirmation
    outlier_confirmations: int = 2
    edge_tolerance: float = 24.0     # board units outside the board that are still accepted

class PointerTracker:
    def __init__(self, mapper: BoardMapper | None, board: BoardSpec, config: FilterConfig | None = None) -> None:
        """mapper=None means identity mapping (tests on a video before calibration exists)."""
    def update(self, detection: DetectionLike | None, timestamp: float) -> PointerSample: ...
    def reset(self) -> None: ...
```

`DetectionLike` (in `whiteboard.common.types`) only has `found` and `pointer_px`: the `HandDetection` of subsystem 02
satisfies it, and 04 never imports 02.

## Requirements

- [x] Correct image -> board mapping (the homography of subsystem 03, applied with `apply_homography`)
- [x] Smoothing that removes jitter without noticeable lag (One Euro filter, adaptive cut-off)
- [x] `visible=False` after the hold period; the last board position is kept for the click logic
- [x] Reject isolated outlier detections (single-frame jumps)
- [x] Identity mapping available (`mapper=None`)

## Dev vs demo

Used in `demo` only. In `dev` the mouse already gives board coordinates.

## Algorithm

For each frame, `PointerTracker.update` does:

1. **Map**: `board = H * image` (homogeneous coordinates, then division by the third coordinate). The camera point comes from the straightened frame (lens correction, subsystem 03), so H is applied to straight lines only.
2. **Check**: the point must be finite and at most `edge_tolerance` units outside the board; a small overshoot is
   clamped to the board edge, anything farther is ignored (as if the hand were lost).
3. **Outlier**: if the speed since the last accepted point is above `max_speed`, the new point is only accepted after
   `outlier_confirmations` consecutive frames that agree; until then the previous position is held.
4. **Smooth** with the One Euro filter (Casiez et al., 2012). With `tau = 1 / (2 pi fc)` and `alpha = 1 / (1 + tau / dt)`:
   the speed is low-pass filtered (`derivative_cutoff`), then the cut-off becomes `fc = min_cutoff + beta * |speed|`
   and the position is `x = alpha * x_new + (1 - alpha) * x_previous`. Slow hand: low cut-off, no jitter.
   Fast hand: high cut-off, no lag.
5. **Hold**: if no valid point arrives, the last position stays visible for `hold_s` seconds, then `visible=False`
   (the last position is still stored, the click logic decides how long it can be used: see 05).

## Predefined functions used (justification)

| Function | Why we use it | Reimplemented ourselves? |
|----------|---------------|--------------------------|
| `np.linalg.inv` | inverse of the homography for `board_to_image` | No |
| `np.clip`, `math.dist`, `math.isfinite` | clamping, distances, validity | No |
| `apply_homography`, One Euro filter, outlier and hold logic | the pointer stability | **Yes** |

## Configuration

Section `tracker:` of `config/default.yaml`: the same names as `FilterConfig` above. Tune them on the real setup.

## Degenerate cases (what actually happens)

| Case | Result |
|------|--------|
| No hand | the last position is held for `hold_s`, then `visible=False` |
| Point far outside the board | ignored (hand considered lost) |
| Single-frame jump above `max_speed` | ignored, previous position held |
| A real fast move (jump confirmed on 2 frames) | accepted, the filter restarts at the new point |
| Point mapped to infinity | `image_to_board` returns `None`, ignored |
| `mapper=None` | camera pixels are used as board units (identity) |

## Testing

| Function | Tests | Status |
|----------|-------|--------|
| mapping, filter, hold, outliers, edges | `tests/mapping_test/test_tracker.py` | done |
