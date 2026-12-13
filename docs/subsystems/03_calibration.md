# Subsystem: Calibration

## Responsibility

Associate the 4 board corners seen in the camera image with the 4 corners of the board coordinate system, estimate
the image->board homography with NumPy (DLT), validate it, and save/load it.

Owner: **Geometry** | Package: `src/whiteboard/calibration/` | Depends on: `common` | Used by: `mapping`, `app`

## Interface

```python
@dataclass(frozen=True)
class CalibrationResult:
    homography: FloatArray                   # (3, 3), image -> board
    image_corners: FloatArray                # (4, 2) order: TL, TR, BR, BL
    board: BoardSpec
    reprojection_error: float                # board units, mean over validation points
    created_at: str                          # ISO date

def estimate_homography(src_pts: FloatArray, dst_pts: FloatArray) -> FloatArray:
    """DLT with N >= 4 correspondences, returns normalised (3, 3) matrix."""

def apply_homography(H: FloatArray, pts: FloatArray) -> FloatArray:
    """(N, 2) -> (N, 2), handles the homogeneous division."""

def reprojection_error(H: FloatArray, src_pts: FloatArray, dst_pts: FloatArray) -> float: ...

def board_corners(board: BoardSpec) -> FloatArray:
    """(4, 2): TL, TR, BR, BL in board units."""

def build_calibration(image_corners, board, image_size=None, confidence=1.0, lens="none") -> CalibrationResult:
    """Validate the 4 corners (TL, TR, BR, BL) and build the homography."""

def save_calibration(result: CalibrationResult, path: str) -> None: ...
def load_calibration(path: str) -> CalibrationResult: ...
```

## Requirements

- [ ] Homography estimated by our own DLT (NumPy SVD), not a black-box call
- [ ] Corner selection (click on the camera image) in a fixed order: TL, TR, BR, BL
- [ ] Validation: reprojection error plus a check at points not used for the fit (centre, edge midpoints)
- [ ] Save and reload calibration so the demo does not start from scratch
- [ ] Clear error on degenerate input (collinear corners, wrong order)
- [ ] Explain the coordinate systems and the mapping in the report

## One calibration chain

There is a single way to produce `board.json`: `demo/calibrate_projector.py`
(`--board-only` when no projector is available). Order: `calibrate_camera.py` (once per lens) ->
`calibrate_projector.py`. The detector is `find_board_quad` (`projector_calibration/core.py`);
the lens fingerprint (`lens_id`) is stored in `board.json` and checked at start-up.

## Dev vs demo

Used in `demo` only. In `dev` there is no calibration: the mouse already gives board coordinates. Develop it from a still photo of the board and synthetic homographies.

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
