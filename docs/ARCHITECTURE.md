# Architecture

## 1. Goal

Turn a whiteboard into an interactive surface. A fixed camera looks at the board, a projector displays the
interface on it, the teacher points with a **laser** and clicks with a **two-button remote**.

## 2. Main interaction pipeline

```
 +--------+   +-----------+   +-------------+   +--------------+   +-----------+   +-----------------+
 | Camera |-->| Laser     |-->| Image->board|-->| Remote key   |-->| Click at  |-->| Update projected|
 | frame  |   | detection |   | coordinates |   | event        |   | pointer   |   | interface       |
 |  (01)  |   |   (02)    |   |  (03, 04)   |   |    (05)      |   | (05, 08)  |   | (06,07,09,10)   |
 +--------+   +-----------+   +-------------+   +--------------+   +-----------+   +-----------------+
```

The pointer is updated continuously. A key event triggers a left or right click at the **last known** pointer position.

## 3. Coordinate systems

| Name | Origin | Axes | Unit | Used by |
|------|--------|------|------|---------|
| **Image** | top-left pixel of the camera frame | x right, y down | camera pixels | 01, 02, 03 |
| **Board** | top-left corner of the board | x right, y down | **pixels of the rendered interface** (`BoardSpec`) | 04 to 10 |

Decision: board units are the pixels of the interface we render (default 1280x720). The homography maps the
camera image directly to the interface, so what the projector shows and what the pointer coordinates mean are the
same space. No extra conversion at display time.

Image -> board uses a 3x3 homography `H` estimated from the 4 board corners (subsystem 03), applied in 04.

## 4. Shared types (`src/whiteboard/common/types.py`)

These are the only objects that cross subsystem boundaries. **Phase 0 task:** create this file from the code below
(all four members review it). Changing it afterwards requires the team's agreement.

```python
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.floating]
Point = tuple[float, float]

@dataclass(frozen=True)
class BoardSpec:
    width: int = 1280               # board units (= interface pixels)
    height: int = 720

@dataclass(frozen=True)
class PointerSample:
    timestamp: float                # seconds, monotonic clock
    visible: bool                   # False when the laser is not found
    image_xy: Point | None          # camera pixels (None if not visible)
    board_xy: Point | None          # board units, smoothed (None if never seen yet)
    confidence: float               # 0..1

class ClickKind(Enum):
    LEFT = "left"
    RIGHT = "right"

@dataclass(frozen=True)
class ClickEvent:
    kind: ClickKind
    board_xy: Point                 # pointer position at the time of the key press
    timestamp: float
```

## 5. Subsystems and dependencies

| # | Package | Role | Depends on | Owner role |
|---|---------|------|-----------|-----------|
| 01 | `camera` | produce frames (webcam, video file, synthetic) | common | Perception |
| 02 | `detection` | find the laser dot in a frame | common | Perception |
| 03 | `calibration` | estimate and validate the image->board homography | common | Geometry |
| 04 | `mapping` | apply the homography, smooth the pointer, produce `PointerSample` | 03, common | Geometry |
| 05 | `input` | read remote/keyboard events, turn them into `ClickEvent` | common | Interaction |
| 06 | `drawing` | canvas, pens, strokes | common | Interaction |
| 07 | `rendering` | compose the scene, display window / projector | common | Interface |
| 08 | `ui` | menus, submenus, hit-testing, actions | common | Interface |
| 09 | `content` | image viewer + zoom, lesson pages, draggable objects | common | Interface |
| 10 | `app` | state machine, main loop, dev tools, config | all | Interaction |

Dependency rules:
- Subsystems 01 to 09 depend **only on `common`** (plus 03 for 04). They never import each other.
- Only `app` (10) wires subsystems together. This is what lets four people work in parallel.
- Data flows through the shared types of section 4, never through private attributes.

## 6. One iteration of the main loop (`app`)

```
frame      = camera.read()
detection  = detector.detect(frame.image)
pointer    = tracker.update(detection, frame.timestamp)     # PointerSample, board units
for key in input_source.poll():
    click = click_generator.translate(key, pointer)         # ClickEvent | None
    if click: actions = ui.handle_click(click) ; app.apply(actions)
scene      = app.current_scene(pointer)                     # menu / drawing / image / lesson
renderer.show(renderer.compose(scene, pointer))
```

## 7. Run modes

| | `dev` | `demo` |
|---|---|---|
| Frame source | none or recorded video | webcam |
| Pointer source | mouse position over the window | laser detection + calibration |
| Click source | keyboard (2 keys) via window events | remote via global key listener |
| Output | normal window | fullscreen on projector |

The pointer source and click source are swapped behind two small interfaces (`PointerSource`, `InputSource`),
so the rest of the app does not know which mode runs.

## 8. Design constraints to keep in mind

- **Laser vs projected light:** the projector adds light on the board. A dark interface background makes the laser
  dot much easier to isolate. Decide this early (07 and 02 owners together).
- **Laser dot is tiny and saturated:** prefer a brightness/saturation test over a pure hue test (02).
- **Lost pointer:** the laser can disappear for a few frames. The tracker holds the last position briefly (04).
- **Latency:** target under about 100 ms from laser motion to pointer movement on screen.
- **Reliability beats features:** the demo must not need code changes. Keep a calibration file loader and sane defaults.

## 9. Testing strategy

- Unit tests per subsystem, no hardware (`tests/`).
- Synthetic frames (a dot on a dark background) and recorded videos replace the camera.
- `dev` mode replaces camera + remote + projector for all interface work.
- Integration smoke test: synthetic frame source -> detection -> mapping -> `PointerSample` in expected board units.
