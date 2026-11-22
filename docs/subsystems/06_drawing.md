# Subsystem: Drawing

## Responsibility

Hold the drawing canvas: strokes, pen colour and thickness, clear and undo. Drawing primitives (line, disk) are
implemented with NumPy. The pointer position (from the hand) feeds the strokes.

Owner: **Interaction** | Package: `src/whiteboard/drawing/` | Depends on: `common` | Used by: `app`, `rendering`

## Interface

```python
@dataclass(frozen=True)
class Pen:
    color_bgr: tuple[int, int, int] = (0, 0, 255)
    thickness: int = 4

PEN_PRESETS: dict[str, Pen]          # at least 2 colours or 2 thicknesses

class Canvas:
    def __init__(self, width: int, height: int,
                 background: tuple[int, int, int] = (0, 0, 0)) -> None: ...
    def begin_stroke(self, pen: Pen, xy: tuple[float, float]) -> None: ...
    def add_point(self, xy: tuple[float, float]) -> None: ...
    def end_stroke(self) -> None: ...
    def clear(self) -> None: ...
    def undo(self) -> None: ...
    @property
    def is_drawing(self) -> bool: ...
    def render(self) -> NDArray[np.uint8]:      # (H, W, 3), BGR
        ...

def draw_line(image: NDArray[np.uint8], p0: tuple[int, int], p1: tuple[int, int],
              color: tuple[int, int, int], thickness: int) -> None:
    """Bresenham-style line, in place."""

def draw_disk(image: NDArray[np.uint8], center: tuple[int, int], radius: int,
              color: tuple[int, int, int]) -> None: ...
```

## Requirements

- [ ] Draw, change pen (>= 2 colours or thicknesses), clear
- [ ] Continuous strokes with no gaps when the pointer moves fast (interpolate between samples)
- [ ] Strokes stored as point lists so undo and redraw are possible
- [ ] Open decision to settle with the Interface owner: what starts/stops a stroke (proposal: left click toggles pen down/up)
- [ ] Drawing region limited to the board area (not over the menu)

## Dev vs demo

Identical in both modes. It only receives points and returns an image.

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
