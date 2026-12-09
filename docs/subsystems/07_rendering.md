# Subsystem: Rendering

## Responsibility

Compose the final interface image (scene layers + visible pointer) and show it in a window, normal in `dev` mode
or fullscreen on the projector in `demo` mode.

Owner: **Interface** | Package: `src/whiteboard/rendering/` | Depends on: `common` | Used by: `app`

## Interface

```python
@dataclass(frozen=True)
class RenderConfig:
    window_name: str = "Smart Whiteboard"
    fullscreen: bool = False
    monitor_index: int = 0                       # projector monitor
    pointer_radius: int = 10
    pointer_color: tuple[int, int, int] = (0, 255, 255)
    background: tuple[int, int, int] = (20, 20, 20)   # dark reduces glare on the board
    show_debug: bool = False                     # NEW: fps + pointer coordinates overlay

@dataclass
class Scene:                                     # NEW: both fields default to an empty list
    layers: list[NDArray[np.uint8]]              # each (H, W, 3) BGR, drawn bottom to top
    overlays: list[Callable[[NDArray[np.uint8]], None]]   # menu, text, ... draw on the frame

class Renderer:
    def __init__(self, board: BoardSpec, config: RenderConfig | None = None) -> None: ...
    def compose(self, scene: Scene, pointer: PointerSample | None) -> NDArray[np.uint8]: ...
    def show(self, frame: NDArray[np.uint8]) -> None: ...
    def poll(self, delay_ms: int = 1) -> int: ...         # NEW: refresh window, return key code or -1
    @property
    def mouse_position(self) -> Point | None: ...         # NEW: mouse over the window (dev pointer)
    def set_fullscreen(self, on: bool) -> None: ...
    def close(self) -> None: ...

def blit(dst: NDArray[np.uint8], src: NDArray[np.uint8], x: int, y: int,
         alpha: float = 1.0) -> None:
    """Paste src onto dst at (x, y) with clipping and optional blending."""

def draw_pointer(frame: NDArray[np.uint8], xy: tuple[float, float], visible: bool,
                 config: RenderConfig) -> None: ...
```

### Shared drawing tools: `whiteboard.common.drawing` (NEW, to validate with the team)

`ui` (08) and `content` (09) need to draw rectangles, text and images, but subsystems 01 to 09 may only depend on
`common` (see `ARCHITECTURE.md`, section 5): they cannot import `rendering`. The low-level tools therefore live in
`common/drawing/` and `rendering` re-exports them (`from whiteboard.rendering import blit` still works).

```python
def blit(dst, src, x, y, alpha=1.0) -> None: ...               # paste with clipping / alpha
def fill_rect(dst, x, y, w, h, color, alpha=1.0) -> None: ...
def draw_rect_outline(dst, x, y, w, h, color, thickness=2) -> None: ...
def draw_rounded_rect(dst, x, y, w, h, radius, fill=None, outline=None, thickness=2, alpha=1.0) -> None: ...  # anti-aliased
def vertical_gradient(width, height, top, bottom) -> NDArray[np.uint8]: ...   # (H, W, 3) background image
def draw_disk(frame, cx, cy, radius, color) -> None: ...
def draw_ring(frame, cx, cy, radius, thickness, color) -> None: ...
def draw_text(frame, text, xy, scale=1.0, color=(255, 255, 255), thickness=2, anchor="topleft") -> None: ...
def text_size(text, scale=1.0, thickness=2) -> tuple[int, int]: ...
```

All of them work in place on BGR `uint8` images of shape `(H, W, 3)` and clip to the image.

> **Interface changes to validate with the team** (marked NEW): `show_debug`, default values of `Scene`,
> `Renderer.poll`, `Renderer.mouse_position`, and `common/drawing/`. `poll` and `mouse_position` are needed because
> OpenCV only refreshes the window and delivers key/mouse events inside `cv2.waitKey`, and in `dev` mode the app
> needs the mouse position and the two click keys from this window. `app` (10) should call `poll()` once per loop
> iteration.

## Requirements

- [x] Output resolution equals `BoardSpec` so board coordinates equal interface pixels
- [x] Visible pointer, with a different look when the hand is lost
- [x] Fullscreen on a chosen monitor (projector) toggled from config (choosing a monitor needs the optional
      `screeninfo` package, not in `requirements.txt`)
- [x] Text drawing for menus (justified use of `cv2.putText`)
- [x] Optional debug overlay (fps, pointer coordinates), off by default

## Dev vs demo

Same class in both modes. Only the config changes: `fullscreen` and `monitor_index` (projector) in `demo`.
In `dev`, `app` reads `renderer.mouse_position` as the pointer and the two click keys from `renderer.poll()`.

## Algorithm

**Composition (`compose`).** A new `(H, W, 3)` `uint8` array is allocated at the `BoardSpec` size and filled with the
background color. Then, in this order: every layer is pasted at (0, 0) with `blit`, every overlay callable draws on the
frame, the pointer is drawn, and the debug text if enabled. The pointer is last so it is never hidden by a menu.

**Clipping (`clip_box`).** To paste a `w x h` image at `(x, y)` into a `W x H` frame, the visible box is
`x0 = max(x, 0)`, `y0 = max(y, 0)`, `x1 = min(x + w, W)`, `y1 = min(y + h, H)`. If `x1 <= x0` or `y1 <= y0` nothing is
visible and we return. Otherwise the source patch is `src[y0-y : y1-y, x0-x : x1-x]` and the destination region is
`dst[y0:y1, x0:x1]`: both are NumPy views, so no pixel loop is needed.

**Alpha blending (`blit`).** For `0 < alpha < 1`: `out = alpha * src + (1 - alpha) * dst`, computed in `float32` on the
visible region only, then rounded back to `uint8`. `alpha` is clamped to [0, 1]. With `alpha == 1` the patch is copied
directly (fast path).

**Disk and ring (`draw_disk`, `draw_ring`).** On the bounding box of the circle (clipped to the frame), build the squared
distance to the center `d2 = (x - cx)^2 + (y - cy)^2` with `np.ogrid`. A disk is `d2 <= r^2`; a ring is
`(r - t)^2 <= d2 <= r^2`. Squared distances avoid a square root.

**Rounded rectangle (`draw_rounded_rect`).** The shape is described by its signed distance field: for each pixel center,
`d` is the distance to the edge of the rounded rectangle (negative inside, positive outside). The coverage of the pixel
is `clip(0.5 - d, 0, 1)`, so a pixel exactly on the edge is half covered: corners are smooth (anti-aliased) with no
extra work. The outline is `coverage(outer shape) - coverage(shape shrunk by thickness)`. Both layers are blended onto
the destination with the same alpha formula as `blit`. The coverage arrays depend only on the size, so they are cached
(`functools.lru_cache`), which cut the cost of a menu screen by about a quarter.

**Gradient (`vertical_gradient`).** A column of `height` colors is interpolated linearly between `top` and `bottom`
(`(1 - t) * top + t * bottom`, `t` from 0 to 1) and repeated on every column by broadcasting.

**Text and French accents (`draw_text`, `text_size`).** Text is drawn with `cv2.putText`. Whether the installed
OpenCV can draw an accented letter depends on its version (OpenCV 5 can; the 4.x versions allowed by
`requirements.txt` only know ASCII and draw "?"). For each non-ASCII character we test once whether `cv2.putText`
draws something different from "?" (`_native`, cached). If yes, OpenCV draws it. If not, `common/drawing/glyphs.py`
draws it: an accented letter is split with `unicodedata.normalize("NFD", ...)` into a base letter and a combining mark,
the letter is drawn by `cv2.putText` and the mark (acute, grave, circumflex, diaeresis, cedilla) is drawn with a few
anti-aliased lines or circles, placed from the measured height of the drawn letters (we draw an "x" and an "E" and
measure the white pixels, because `cv2.getTextSize` gives the same height for every text). The signs `²`, `³`, `√`,
`×` and `°` are drawn the same way, typographic punctuation is replaced by ASCII (`’` -> `'`, `−` -> `-`, `œ` -> `oe`),
and anything else stays "?". Text with no such character takes the usual single `cv2.putText` call.

**Pointer (`draw_pointer`).** Visible: white outline ring (radius + 3) and a filled disk in `pointer_color`. Lost: only a
ring at 40 % of the pointer color, so the user sees the last known position and knows it is stale. Coordinates are
rounded to the nearest pixel. (`PointerSample.board_xy` keeps the last known position when the hand is lost, which is
what the lost ring shows.)

**Debug overlay.** fps is the exponential average (factor 0.9) of `1 / (time between two compose calls)`.

## Predefined functions used (justification)

| Function | Why we use it | Reimplemented ourselves? |
|----------|---------------|--------------------------|
| `cv2.putText`, `cv2.getTextSize` | Rendering a font is outside the scope of the project; the `FONT_HERSHEY_DUPLEX` font (rounder than SIMPLEX) is enough for menu labels and lessons | No (letters only) |
| `unicodedata.normalize` (standard library) | Split an accented letter into base letter and mark | No |
| `cv2.namedWindow`, `cv2.imshow`, `cv2.waitKey`, `cv2.destroyWindow` | Window display and events (allowed by the assignment) | No |
| `cv2.setWindowProperty`, `cv2.moveWindow` | Fullscreen and window placement on the projector | No |
| `cv2.setMouseCallback` | Mouse position used as the pointer in `dev` mode | No |
| `np.ogrid`, array slicing, `np.rint` | Basic array operations | n/a |
| Pasting, alpha blending, rectangles, rounded rectangles, gradients, disks, rings, clipping | Core drawing primitives | **Yes** (NumPy only) |
| `functools.lru_cache` | Cache the coverage masks of rounded rectangles (same sizes every frame) | n/a |

## Configuration

`config/default.yaml` currently has `render.window_name`, `render.fullscreen` and `render.monitor_index`. The other
parameters below are `RenderConfig` defaults; add them to the YAML if we want to tune them without touching code.

| Parameter | Default | Description |
|-----------|---------|-------------|
| `window_name` | `Smart Whiteboard` | Window title |
| `fullscreen` | `false` | Start fullscreen (demo mode) |
| `monitor_index` | `0` | Projector monitor; ignored with a warning if `screeninfo` is not installed |
| `pointer_radius` | `10` | Pointer disk radius in board pixels |
| `pointer_color` | `(0, 255, 255)` | BGR color of the pointer (yellow) |
| `background` | `(20, 20, 20)` | Frame background (dark reduces glare on the board) |
| `show_debug` | `false` | Show fps and pointer coordinates |

## Degenerate cases (what actually happens)

| Case | Result |
|------|--------|
| Layer of a different size than the board | Pasted at (0, 0) and clipped; no error |
| Image not `(H, W, 3)` `uint8` given to `blit` / `fill_rect` | `ValueError` |
| `show()` with a frame that does not match `BoardSpec` | `ValueError` before any window is opened |
| Pointer is `None`, or `board_xy` is `None` | No pointer drawn |
| Pointer outside the board or on its border | Clipped, no crash |
| `alpha <= 0` / `alpha >= 1` | Nothing drawn / plain paste (clamped) |
| Empty or negative rectangle, negative radius, zero thickness | Nothing drawn |
| Unknown text anchor | `ValueError` |
| `close()` called twice or before any window | Safe no-op |
| `monitor_index > 0` without `screeninfo` or with a missing monitor | Warning in the log, stays on the current monitor |

## Performance targets

Measured on a 1280x720 frame with a gradient layer, a menu overlay (3 translucent buttons, text) and a pointer:
about **6 ms per `compose`** (about 160 fps possible), well under the 100 ms latency target in `ARCHITECTURE.md`. No
optimisation needed for now. Re-measure with the real scene on the demo computer.

## Testing

Tests live in `tests/` and run with `pytest`. No hardware needed (no window is opened).

| Function | Planned tests | Status |
|----------|---------------|--------|
| `blit` (`tests/common/test_blit_fill.py`) | normal paste, clipping on all sides, fully outside, alpha blend, alpha 0 and clamp, bad image types | done |
| `fill_rect`, `draw_rect_outline` (same file) | color and clipping, empty rectangle, outline leaves the inside untouched | done |
| `draw_rounded_rect`, `vertical_gradient` (`tests/common/test_rounded.py`) | filled corners cut by the radius, anti-aliasing, outline only, fill + outline, radius 0, huge radius, alpha, clipping, empty size, thick outline, bad image; gradient shape, end colors, monotonic, invalid sizes | done |
| French text (`tests/common/test_text_accents.py`) | with the fallback forced (as on OpenCV 4): marks above, below (cedilla) and over capitals, widths, `²` smaller and raised, maths signs, ASCII replacements, unknown character, empty text, centered, clipped at the border; real font always draws | done |
| `draw_disk`, `draw_ring` (`tests/common/test_shapes_text.py`) | area close to pi r^2, clipping, radius 0 and negative, hollow ring, invalid thickness | done |
| `draw_text`, `text_size` (same file) | size grows with scale and length, pixels inside the box, centered anchor, bad anchor | done |
| `Renderer.compose` (`tests/rendering/test_renderer.py`) | output size, layer order, wrong-size layer, overlay order, visible/lost/none pointer, border pointer, debug overlay | done |
| `Renderer.show` / `close` (same file) | wrong shape rejected, close without window | done |
| Window, fullscreen, mouse, monitor choice | Needs a real display | **to check by hand on a real machine** |

A runnable demo is in `demo/rendering_demo.py` (`--snapshot out.png` saves one frame without opening a window).
