# Subsystem: Hand Tracking

## Responsibility

Find the user's hand in each camera frame and return the position of one landmark (by default the **index
fingertip**) in camera pixels. The hand replaces the laser: it is the "virtual mouse" that moves the pointer.
The teacher allows a hand-tracking library for this subsystem (MediaPipe Hand Landmarker). Everything after it
(mapping, smoothing, clicks, interface) stays our own code.

Owner: **Perception** | Package: `src/whiteboard/hand_tracking/` | Depends on: `common` | Used by: `app`, `mapping` (through `DetectionLike`)

## Interface

```python
@dataclass(frozen=True)
class HandTrackerConfig:
    model_path: str = "assets/models/hand_landmarker.task"
    num_hands: int = 1
    min_detection_confidence: float = 0.6
    min_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.5
    pointer_landmark: int = 8                # 8 = index fingertip (see numbering below)

@dataclass(frozen=True)
class HandDetection:                          # satisfies common.types.DetectionLike
    found: bool
    pointer_px: tuple[float, float] | None    # chosen landmark, camera pixels, sub-pixel
    landmarks_px: FloatArray | None           # (21, 2) all landmarks in camera pixels, for debug / gestures
    confidence: float                         # 0..1

class HandTracker:
    def __init__(self, config: HandTrackerConfig | None = None) -> None: ...
    def track(self, frame_bgr: NDArray[np.uint8], timestamp: float) -> HandDetection:
        """One frame in, one detection out. Never raises when no hand is visible."""
    def close(self) -> None: ...

def extract_pointer(landmarks_px: FloatArray, index: int = 8) -> tuple[float, float]:
    """Pure function: pick one landmark. Testable without MediaPipe."""
```

### Landmark numbering (MediaPipe, 21 points per hand)

| Index | Point |
|-------|-------|
| 0 | wrist |
| 4 | thumb tip |
| 8 | **index fingertip (default pointer)** |
| 12 / 16 / 20 | middle / ring / pinky tips |

## Requirements

- [ ] Track one hand in real time on the demo laptop; measure fps and latency early
- [ ] Return `found=False` (never an exception) when no hand is visible
- [ ] Convert frames from BGR (OpenCV) to RGB before giving them to MediaPipe
- [ ] Use the video running mode with increasing timestamps (milliseconds) so tracking is reused between frames
- [ ] Store the model file (`.task`) in `assets/models/` and commit it: the demo must not need internet
- [ ] Document the limits: hand leaving the image, body occluding the hand, projected light and shadows on the hand, several people in the frame, motion blur
- [ ] Keep the pointer landmark configurable (`pointer_landmark`)

## Open decisions (settle in the team, then record here)

| Question | Why it matters |
|----------|----------------|
| Which landmark is the pointer? (proposal: index tip, 8) | the fingertip is the most natural "mouse" point, the palm centre is more stable but less precise |
| **Parallax**: the hand is in front of the board, not on it | the homography (03) is exact only for points on the board plane. A fingertip a few centimetres in front appears shifted in the image. The pointer therefore acts like an "air mouse" with visual feedback (the user sees the projected pointer and corrects). Measure this error on day 1, and ask the teacher whether the hand is expected to touch the board |
| Does the hand also click (e.g. pinch)? | the remote already provides clicks. A gesture click would be an extra feature, not a requirement |

## Dev vs demo

Used in `demo` only. In `dev` the mouse replaces the hand, so hand tracking is not called. Develop and tune it on recorded videos of a hand (`data/recordings/`).

## Algorithm

_TODO (owner): describe the calculations step by step, with formulas or short code snippets._

## Predefined functions used (justification)

| Function | Why we use it | Reimplemented ourselves? |
|----------|---------------|--------------------------|
| MediaPipe Hand Landmarker | allowed by the teacher: hand detection is a trained-model task, libraries are the reliable choice | No |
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
