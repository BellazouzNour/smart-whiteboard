# Subsystem: Laser Detection

## Responsibility

Find the laser dot in a camera frame and return its sub-pixel centroid and a confidence value. The pointer for
drawing and clicking is a laser (easier to isolate than a hand). Basic operations are implemented with NumPy.

Owner: **Perception** | Package: `src/whiteboard/detection/` | Depends on: `common` | Used by: `app`, `mapping`

## Interface

```python
@dataclass(frozen=True)
class DetectorConfig:
    color: str = "red"               # "red" | "green"
    min_brightness: int = 200        # V channel threshold
    min_saturation: int = 80
    hue_ranges: tuple[tuple[int, int], ...] = ((0, 10), (170, 180))
    blur_kernel: int = 3
    min_area_px: int = 2
    max_area_px: int = 400

@dataclass(frozen=True)
class Detection:
    found: bool
    centroid_px: tuple[float, float] | None    # image pixels, sub-pixel
    area_px: float
    confidence: float                          # 0..1
    mask: NDArray[np.uint8] | None = None      # binary mask, only for debug display

class LaserDetector:
    def __init__(self, config: DetectorConfig | None = None) -> None: ...
    def set_roi(self, roi_mask: NDArray[np.bool_] | None) -> None:
        """Restrict detection to the board area (from calibration)."""
    def detect(self, frame_bgr: NDArray[np.uint8]) -> Detection: ...
```

### Module-level functions (to implement with NumPy)

| Function | Signature | Returns |
|----------|-----------|---------|
| `bgr_to_hsv` | `(image_bgr)` | `(H, W, 3)` HSV array |
| `threshold_color` | `(hsv, config)` | binary mask `(H, W)` |
| `box_blur` / `median_filter` | `(image, kernel)` | filtered image (noise reduction) |
| `erode` / `dilate` | `(mask, kernel)` | morphological result |
| `largest_blob` | `(mask)` | binary mask of the best candidate blob |
| `centroid` | `(mask)` | `(x, y)` float, intensity-weighted if useful |

## Requirements

- [ ] Detect the laser dot at several distances and under projected light
- [ ] Return `found=False` (never an exception) when nothing is detected
- [ ] Reject small noise and large bright areas (screen reflections, projected white)
- [ ] ROI support to ignore everything outside the board
- [ ] Documented limits: ambient light, projector white, reflective surfaces, laser colour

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
