# Subsystem: Camera Acquisition

## Responsibility

Produce timestamped BGR frames from a webcam or a recorded video file, behind one common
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
```

## Requirements

- [ ] Open a webcam by index and a video file by path with the same class
- [ ] Fixed resolution and fps requested; actual values read back and logged
- [ ] Fail with a clear error if the device cannot be opened
- [ ] A recorded video plays through `OpenCVCamera` exactly like a webcam, so tests are repeatable without hardware
- [ ] Record a short video helper (`scripts/`) to share hand recordings (a hand pointing at the board) with the team (`data/recordings/`)

## Dev vs demo

Used in `demo` only. In `dev` there is no camera (the mouse is the pointer). For tests without hardware use a recorded video through `OpenCVCamera`.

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
