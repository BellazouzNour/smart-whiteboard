# Architecture

## 1. Goal

Turn a whiteboard into an interactive surface. A fixed camera looks at the board, a projector displays the
interface on it, the teacher points with their **hand** (tracked by the camera, used as a virtual mouse) and clicks with a **two-button remote**.

## 2. Main interaction pipeline

```
 +--------+   +-----------+   +-------------+   +--------------+   +-----------+   +-----------------+
 | Camera |-->| Hand      |-->| Image->board|-->| Remote key   |-->| Click at  |-->| Update projected|
 | frame  |   | tracking  |   | coordinates |   | event        |   | pointer   |   | interface       |
 |  (01)  |   |   (02)    |   |  (03, 04)   |   |    (05)      |   | (05, 08)  |   | (06,07,09,10)   |
 +--------+   +-----------+   +-------------+   +--------------+   +-----------+   +-----------------+
```
In demo mode, each camera frame is straightened with the lens calibration (calibration/intrinsics.py) before hand tracking and calibration use it.

The pointer is updated continuously. A key event triggers a left or right click at the **last known** pointer position.

## 3. Coordinate systems

| Name | Origin | Axes | Unit | Used by |
|------|--------|------|------|---------|
| **Image** | top-left pixel of the camera frame | x right, y down | camera pixels | 01, 02, 03 |
| **Board** | top-left corner of the board | x right, y down | **pixels of the rendered interface** (`BoardSpec`) | 04 to 10 |
| **Projector** | top-left pixel of the projected image | x right, y down | projector pixels | 03 (pre-warp), 07 |

Pixel convention: a coordinate is the INDEX of a pixel, so the last pixel of the board is (W-1, H-1), not (W, H).
Corners, homographies, validation points and the projector pre-warp all use it; a calibration file written with
another convention is refused (`projector.json` version 2).

Decision: board units are the pixels of the interface we render (default 1280x720). The homography maps the
camera image directly to the interface, so what the projector shows and what the pointer coordinates mean are the
same space. No extra conversion at display time.

Image -> board uses a 3x3 homography `H` estimated from the 4 board corners (subsystem 03), applied in 04.

## 4. Shared types (`src/whiteboard/common/types.py`)

These are the only objects that cross subsystem boundaries. **The code lives in `common/types.py`, which is the
single source of truth** (do not copy it here). Changing it requires the team's agreement.

| Type | What it is | Produced by | Used by |
|------|-----------|-------------|---------|
| `Point`, `FloatArray` | aliases: `(x, y)` tuple, NumPy float array | - | all |
| `BoardSpec` | size of the board coordinate system (width, height) | config | 03, 04, 06, 07, 08, 09 |
| `Rect` | rectangle `(x, y, w, h)` with `contains(point)` | - | 08, 09 |
| `DetectionLike` | what mapping reads from a detection (`found`, `pointer_px`), so 04 never imports 02 | 02 satisfies it | 04 |
| `PointerSample` | pointer state at one instant (`visible`, `image_xy`, `board_xy`, `confidence`) | 04 (or the mouse in `dev`) | 05, 06, 07, 08, `app` |
| `ClickKind`, `ClickEvent` | left/right click with the board position | 05 | 08, `app` |

## 5. Subsystems and dependencies

| # | Package | Role | Depends on | Owner role |
|---|---------|------|-----------|-----------|
| 01 | `camera` | produce frames (webcam or recorded video) | common | Perception |
| 02 | `hand_tracking` | find the hand and its pointer landmark (fingertip) in a frame | common | Perception |
| 03 | `calibration` | lens calibration, board detection, camera->board and camera->projector homographies (packages calibration and projector_calibration) | common | Geometry |
| 04 | `mapping` | apply the homography, smooth the pointer, produce `PointerSample` | 03, common | Geometry |
| 05 | `input` | read remote/keyboard events, turn them into `ClickEvent` | common | Interaction |
| 06 | `drawing` | canvas, pens, strokes, objects | common | Interaction |
| 07 | display (`common/resize`) | zoom, resampling, projected output | common | Interface |
| 08 | `ui` | Qt interface | common, 03 (homography functions), 06 | Interface |
| 09 | content (`ui/desktop_app`) | images and PDF courses | common, 06 | Interface |
| 10 | `app` | state machine, main loop, dev tools, config | all | Interaction |

Dependency rules:
- Subsystems 01 to 09 depend **only on `common`**, except: 04 uses 03, and the interface (08, 09) uses 06 and the matrix functions of 03.
- Only `app` (10) wires subsystems together. This is what lets four people work in parallel.
- Data flows through the shared types of section 4, never through private attributes.

## 6. One iteration of the main loop (`app`)

```
pointer = pointer_source.sample()                 # latest hand position, never blocks
for key in input_source.poll():
    click = click_generator.translate(key, pointer)
    if click: deliver it to the interface as a mouse click
Qt repaints the interface; in demo mode it is pre-warped and sent to the projector
```

## 7. Run modes

| | `dev` | `demo` |
|---|---|---|
| Frame source | none or recorded video | webcam |
| Pointer source | mouse position over the window | hand tracking + calibration |
| Click source | keyboard (2 keys) via window events | remote via global key listener |
| Output | full screen (--windowed to disable) | fullscreen on projector |

The pointer source and click source are swapped behind two small interfaces (`PointerSource`, `InputSource`),
so the rest of the app does not know which mode runs.

## 8. Design constraints to keep in mind

- **Hand tracking is a library (MediaPipe).** Our work is around it: choosing the pointer landmark, smoothing,
  hold-on-loss, mapping to the board, and clicks.
- **Parallax:** the hand is in front of the board, but the homography is exact only on the board plane. The pointer
  is an "air mouse": the user sees the projected pointer and corrects. Measure the error early (02 and 03 owners).
- **Fingertip jitter:** landmarks tremble a few pixels. Smoothing (04) matters, and buttons must be large (08).
- **Lost hand:** the hand leaves the image or is occluded for a few frames. The tracker holds the last position
  briefly (04).
- **Projector light and shadows on the hand** can degrade tracking. Test with the projector on, not only with the
  lights on (Phase 3).
- **Speed:** hand tracking runs every frame in Python. Measure fps early. Target: under about 100 ms from hand motion
  to pointer movement on screen.
- **No internet at the demo:** the MediaPipe model file is stored in `assets/models/` and committed.
- **Reliability beats features:** the demo must not need code changes. Keep a calibration file loader and sane defaults.

## 9. Testing strategy

- Unit tests per subsystem, no hardware (`tests/`).
- Recorded videos of a hand replace the camera. Hand-made `DetectionLike` stubs replace hand tracking in tests of 03 and 04.
- `dev` mode replaces camera + remote + projector for all interface work.
- Integration smoke test: recorded hand video -> hand tracking -> mapping -> `PointerSample` in expected board units.
