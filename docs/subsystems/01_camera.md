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
    mirror: bool = False   # flip left-right; keep False for calibration and mapping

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

- [x] Open a webcam by index and a video file by path with the same class
- [x] Fixed resolution and fps requested; actual values read back and logged
- [x] Fail with a clear error if the device cannot be opened
- [x] A recorded video plays through `OpenCVCamera` exactly like a webcam, so tests are repeatable without hardware
- [ ] Record a short video helper (`scripts/`) to share hand recordings (a hand pointing at the board) with the team (`data/recordings/`)

## Dev vs demo

Used in `demo` only. In `dev` there is no camera (the mouse is the pointer). For tests without hardware use a recorded video through `OpenCVCamera`.

## Algorithm

1. `OpenCVCamera.__init__` opens `cv2.VideoCapture(source)`: an integer is a webcam, a string is a video file.
2. For a webcam only, it requests width, height and fps. A video file already has its own values.
3. The values really obtained are read back (`actual_size`, `actual_fps`) and logged: a webcam may refuse a request.
4. `read()` grabs one image; `None` means end of video or lost camera. With `mirror=True` the image is flipped
   left-right. The image is wrapped in a frozen `Frame` with a monotonic timestamp and a counter.
5. In demo mode, `app/demo_sources.py` wraps the camera in `UndistortedCamera` (subsystem 03) when a lens calibration
   exists: every frame is straightened before use.

## Predefined functions used (justification)

| Function | Why we use it | Reimplemented ourselves? |
|----------|---------------|--------------------------|
| `cv2.VideoCapture`, `.read`, `.set`, `.get`, `.release` | camera and video decoding depend on the operating system and codecs | No |
| `cv2.flip` | mirror option (off by default) | No |
| `time.monotonic` | timestamps that never go back | No |

## Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| `camera.source` | `0` | device index, or path to a recorded video |
| `camera.width`, `camera.height` | 1280, 720 | requested resolution; the calibration is valid only for this resolution |
| `camera.fps` | 30 | requested frame rate |
| `mirror` (`CameraConfig`) | `False` | keep `False`: calibration and mapping assume an unmirrored image |

## Degenerate cases (what actually happens)

| Case | Result |
|------|--------|
| Source cannot be opened | `RuntimeError("Cannot open video source: ...")` |
| Camera refuses the resolution | the real size is logged; the application refuses a calibration made at another size |
| End of video or camera lost | `read()` returns `None` |
| Frames of another size than the lens calibration | `IntrinsicsError`: calibrate the lens again |

## Performance targets

Measured on the demo laptop with `python demo/camera_demo.py` (fps printed on the image): [to fill: fps at 1280x720].

## Testing

| Function | Tests | Status |
|----------|-------|--------|
| video file read like a webcam, mirror, unreadable source | `tests/test_camera.py` (video made on the fly) | done |