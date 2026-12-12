# Subsystem: Drawing

## Responsibility

Hold the drawing canvas: strokes, pen colour and thickness, clear and undo. Drawing primitives (line, disk) are
implemented with NumPy. The pointer position (from the hand) feeds the strokes.

Owner: **Interaction** | Package: `src/whiteboard/drawing/` | Depends on: `common` | Used by: `app`, `rendering`

## Interface

```python
@dataclass(frozen=True)
class Pen:
    color_bgr: tuple[int, int, int] = (0, 0, 255)   # BGR order, like OpenCV: this is red
    thickness: int = 4                              # pixels (drawn width = 2 * (thickness // 2) + 1)

PEN_PRESETS: dict[str, Pen]               # "red", "blue", "green", "white" (thickness 4): action "pen:<name>"
THICKNESS_PRESETS: dict[str, int]         # "thin" 2, "medium" 4, "thick" 10: action "thickness:<name>"

class Canvas:
    def __init__(self, width: int, height: int,
                 background: tuple[int, int, int] = (0, 0, 0)) -> None: ...

    def begin_stroke(self, pen: Pen, xy: tuple[float, float]) -> None:
        """Pen down. Finishes a stroke already in progress. A single click leaves a dot."""

    def add_point(self, xy: tuple[float, float]) -> None:
        """Extend the current stroke (only the last segment is drawn). Ignored when the pen is up."""

    def end_stroke(self) -> None:
        """Pen up."""

    def clear(self) -> None: ...

    def undo(self) -> None:
        """Cancel the stroke in progress if any, otherwise remove the last finished stroke,
        then redraw everything from the stored points. Does nothing on an empty canvas."""

    @property
    def is_drawing(self) -> bool: ...

    def render(self) -> NDArray[np.uint8]:
        """(H, W, 3) BGR image. A copy: callers can modify it without damaging the canvas."""

def draw_line(image: NDArray[np.uint8], p0: tuple[float, float], p1: tuple[float, float],
              color: tuple[int, int, int], thickness: int) -> None:
    """DDA line (one pixel per step on the longer axis, vectorised with NumPy).
    Both endpoints included, clipped at the image borders, drawn in place."""

def draw_disk(image: NDArray[np.uint8], center: tuple[float, float], radius: int,
              color: tuple[int, int, int]) -> None:
    """Filled disk, clipped at the image borders, drawn in place."""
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
