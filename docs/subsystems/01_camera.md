# Subsystem: Camera Acquisition

## Responsibility

Produce timestamped BGR frames from a webcam, a recorded video file, or a synthetic generator, behind one common
interface so the rest of the pipeline never knows the source.

Owner: **Perception** | Package: `src/whiteboard/camera/` | Depends on: `common` | Used by: `app`

## Interface

```python
@dataclass(frozen=True)
class CameraConfig:
    source: int | str = 0            # device index or path to a video file
    width: int = 1280
    height: int = 720
    fps: int = 30

@dataclass(frozen=True)
class Frame:
    image: NDArray[np.uint8]         # shape (H, W, 3), BGR
    timestamp: float                 # seconds, monotonic clock
    index: int                       # frame counter

class FrameSource(Protocol):
    def read(self) -> Frame | None:  # None = no more frames / camera lost
        ...
    def release(self) -> None:
        ...

class OpenCVCamera:                  # webcam or video file
    def __init__(self, config: CameraConfig | None = None) -> None: ...
    def read(self) -> Frame | None: ...
    def release(self) -> None: ...

class SyntheticSource:               # moving bright dot on a dark background, for tests
    def __init__(self, width: int = 1280, height: int = 720,
                 path: Callable[[int], tuple[float, float]] | None = None) -> None: ...
    def read(self) -> Frame | None: ...
    def release(self) -> None: ...
```

## Requirements

- [ ] Open a webcam by index and a video file by path with the same class
- [ ] Fixed resolution and fps requested; actual values read back and logged
- [ ] Fail with a clear error if the device cannot be opened
- [ ] `SyntheticSource` gives known dot positions so detection and mapping can be tested without hardware
- [ ] Record a short video helper (`scripts/`) to share laser recordings with the team (`data/recordings/`)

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
