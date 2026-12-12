# Subsystem: Mapping and Pointer Tracking

## Responsibility

Convert hand-tracking results from image coordinates to board coordinates and make the pointer stable: smoothing, short
memory when the hand disappears, clamping to the board. Produces the `PointerSample` used by the whole app.

Owner: **Geometry** | Package: `src/whiteboard/mapping/` | Depends on: `calibration`, `common` | Used by: `app`

## Interface

```python
class BoardMapper:
    def __init__(self, calibration: CalibrationResult) -> None: ...
    def image_to_board(self, image_xy: tuple[float, float]) -> tuple[float, float]: ...
    def board_to_image(self, board_xy: tuple[float, float]) -> tuple[float, float]: ...
    def is_inside(self, board_xy: tuple[float, float], margin: float = 0.0) -> bool: ...

@dataclass(frozen=True)
class FilterConfig:
    method: str = "ema"              # "none" | "ema" | "median" | "kalman"
    ema_alpha: float = 0.5
    hold_frames: int = 5             # keep last position this many frames after the hand is lost
    outlier_jump: float = 200.0      # board units; larger jumps are suspicious

class PointerTracker:
    def __init__(self, mapper: BoardMapper | None, board: BoardSpec,
                 config: FilterConfig | None = None) -> None:
        """mapper=None means identity mapping (dev mode)."""
    def update(self, detection: DetectionLike | None, timestamp: float) -> PointerSample: ...
    def reset(self) -> None: ...
```

`DetectionLike` is defined in `whiteboard.common.types`: it describes what mapping reads from a detection, only
`found` and `pointer_px`. The `HandDetection` of subsystem 02 satisfies it, and 04 never imports 02.

## Requirements

- [ ] Correct image->board mapping validated on the 4 corners and the board centre
- [ ] Smoothing that removes jitter without noticeable lag (document the trade-off)
- [ ] `visible=False` after the hold period; last board position kept for the click logic
- [ ] Reject isolated outlier detections (single-frame jumps)
- [ ] Identity mapping available for `dev` mode

## Dev vs demo

Used in `demo` only. In `dev` the mouse already gives board coordinates, so `PointerTracker` is bypassed. `mapper=None` (identity mapping) is for testing the camera + hand tracking + smoothing chain on a video before calibration exists.

## Algorithm

_TODO (owner): describe the calculations step by step, with formulas or short code snippets._

## Predefined functions used (justification)

| Function | Why we use it | Reimplemented ourselves? |
|----------|---------------|--------------------------|
| _TODO_   | _TODO_        | _TODO_                   |

## Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| _TODO_    | _TODO_  | _TODO_      |

## Degenerate cases (what actually happens)

| Case | Result |
|------|--------|
| _TODO_ | _TODO_ |

## Performance targets

_TODO: measure first, optimise only if a target is missed._

## Testing

Tests live in `tests/` and run with `pytest`. No hardware needed.

| Function | Planned tests | Status |
|----------|---------------|--------|
| _TODO_   | _TODO_        | todo   |
