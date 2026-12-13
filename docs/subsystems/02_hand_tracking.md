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
- [x] Return `found=False` (never an exception) when no hand is visible
- [x] Convert frames from BGR (OpenCV) to RGB before giving them to MediaPipe
- [x] Use the video running mode with increasing timestamps (milliseconds) so tracking is reused between frames
- [x] Store the model file (`.task`) in `assets/models/` and commit it: the demo must not need internet
- [ ] Document the limits: hand leaving the image, body occluding the hand, projected light and shadows on the hand, several people in the frame, motion blur
- [x] Keep the pointer landmark configurable (`pointer_landmark`)

## Open decisions (settle in the team, then record here)

| Question | Why it matters |
|----------|----------------|
| Which landmark is the pointer? (proposal: index tip, 8) | the fingertip is the most natural "mouse" point, the palm centre is more stable but less precise |
| **Parallax**: the hand is in front of the board, not on it | the homography (03) is exact only for points on the board plane. A fingertip a few centimetres in front appears shifted in the image. The pointer therefore acts like an "air mouse" with visual feedback (the user sees the projected pointer and corrects). Measure this error on day 1, and ask the teacher whether the hand is expected to touch the board. Measured error: [to fill, in cm / board units].|
| Does the hand also click (e.g. pinch)? | Decided: no gesture click, the remote gives the clicks. |

## Dev vs demo

Used in `demo` only. In `dev` the mouse replaces the hand, so hand tracking is not called. Develop and tune it on recorded videos of a hand (`data/recordings/`).

## Algorithm

1. The model file is checked once at start (`FileNotFoundError` with the fix if absent) and the landmarker is built
   ONCE in video mode, so MediaPipe reuses the hand position of the previous frame instead of searching the whole
   image.
2. `track` converts the BGR image to RGB (reversed channels, copied into a contiguous array).
3. The timestamp is converted to integer milliseconds and forced to strictly increase (`max(ms, last + 1)`), as video
   mode requires.
4. `detect_for_video` returns 21 landmarks per hand, as fractions of the image. `landmarks_to_pixels` multiplies x by
   the width and y by the height.
5. `extract_pointer` picks the configured landmark (index fingertip, 8). `result_to_detection` builds the
   `HandDetection`, with the handedness score as confidence.
6. No hand: the shared constant `NOT_FOUND` is returned. If several hands were allowed, the first one is used.

## Limits

Hand outside the image, body hiding the hand, projected light and shadows on the hand, several people in the
frame, motion blur, and parallax (the hand is in front of the board, see above). The jitter of the fingertip is
handled in subsystem 04 (One Euro filter, hold on loss).

## Predefined functions used (justification)

| Function | Why we use it | Reimplemented ourselves? |
|----------|---------------|--------------------------|
| MediaPipe Hand Landmarker | allowed by the teacher: hand detection is a trained-model task | No |
| `np.ascontiguousarray` | the reversed-channel view must be copied for MediaPipe | No |
| landmark to pixel conversion, pointer choice, timestamp handling | the glue around the model | **Yes** |

## Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| `hand_tracker.model_path` | `assets/models/hand_landmarker.task` | model file (committed, no internet needed) |
| `hand_tracker.num_hands` | 1 | hands searched |
| `hand_tracker.min_detection_confidence` | 0.6 | first detection threshold |
| `hand_tracker.min_presence_confidence` | 0.5 | hand still present |
| `hand_tracker.min_tracking_confidence` | 0.5 | tracking kept between frames |
| `hand_tracker.pointer_landmark` | 8 | landmark used as the pointer (8 = index tip) |

## Degenerate cases (what actually happens)

| Case | Result |
|------|--------|
| No hand | `NOT_FOUND` (`found=False`), no exception |
| Model file missing | `FileNotFoundError` with the download instruction |
| Timestamp not increasing | corrected to last + 1 ms |
| Several hands visible | the first one only |

## Performance targets

Measured with `python demo/hand_demo.py`: [to fill: fps and latency]. Target: under about 100 ms from hand motion to pointer.

## Testing

| Function | Tests | Status |
|----------|-------|--------|
| `extract_pointer`, `landmarks_to_pixels`, `result_to_detection` | `tests/test_hand_tracking.py` (no MediaPipe model needed) | done |