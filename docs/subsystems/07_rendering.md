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

@dataclass
class Scene:
    layers: list[NDArray[np.uint8]]              # each (H, W, 3) BGR, drawn bottom to top
    overlays: list[Callable[[NDArray[np.uint8]], None]]   # menu, text, ... draw on the frame

class Renderer:
    def __init__(self, board: BoardSpec, config: RenderConfig | None = None) -> None: ...
    def compose(self, scene: Scene, pointer: PointerSample | None) -> NDArray[np.uint8]: ...
    def show(self, frame: NDArray[np.uint8]) -> None: ...
    def set_fullscreen(self, on: bool) -> None: ...
    def close(self) -> None: ...

def blit(dst: NDArray[np.uint8], src: NDArray[np.uint8], x: int, y: int,
         alpha: float = 1.0) -> None:
    """Paste src onto dst at (x, y) with clipping and optional blending."""

def draw_pointer(frame: NDArray[np.uint8], xy: tuple[float, float], visible: bool,
                 config: RenderConfig) -> None: ...
```

## Requirements

- [ ] Output resolution equals `BoardSpec` so board coordinates equal interface pixels
- [ ] Visible pointer, with a different look when the hand is lost
- [ ] Fullscreen on a chosen monitor (projector) toggled from config
- [ ] Text drawing for menus (justify `cv2.putText` or implement a simple font)
- [ ] Optional debug overlay (fps, pointer coordinates), off by default

## Dev vs demo

Same class in both modes. Only the config changes: `fullscreen` and `monitor_index` (projector) in `demo`.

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
