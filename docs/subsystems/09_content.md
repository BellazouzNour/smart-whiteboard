# Subsystem: Content (Image, Zoom, Lesson, Objects)

## Responsibility

The teaching material shown on the board: image display with zoom, a small lesson made of pages, and draggable
objects. These are the "three other free functionalities" of the project (image and zoom, teaching content,
usability) plus drag and drop.

Owner: **Interface** | Package: `src/whiteboard/content/` | Depends on: `common` | Used by: `app`, `rendering`

## Interface

```python
class ImageViewer:
    def __init__(self, board: BoardSpec) -> None: ...
    def load(self, path: str) -> None: ...
    def zoom_in(self, center: tuple[float, float] | None = None) -> None: ...
    def zoom_out(self, center: tuple[float, float] | None = None) -> None: ...
    def pan(self, dx: float, dy: float) -> None: ...
    def reset_view(self) -> None: ...
    def render(self) -> NDArray[np.uint8]:      # (board.height, board.width, 3)
        ...

def resize(image: NDArray[np.uint8], size: tuple[int, int],
           method: str = "bilinear") -> NDArray[np.uint8]:
    """Our own resize ("nearest" | "bilinear")."""

@dataclass
class LessonPage:
    title: str
    kind: str                                   # "text" | "image" | "draw"
    content: str                                # text, or image path
    
class Lesson:
    def __init__(self, pages: list[LessonPage]) -> None: ...
    def next(self) -> LessonPage: ...
    def previous(self) -> LessonPage: ...
    def goto(self, index: int) -> LessonPage: ...
    @property
    def current(self) -> LessonPage: ...

@dataclass
class DraggableObject:
    id: str
    rect: Rect                                  # from the ui package spec, or its own copy in common
    def contains(self, xy: tuple[float, float]) -> bool: ...
    def move_to(self, xy: tuple[float, float]) -> None: ...

class ObjectLayer:
    def __init__(self, objects: list[DraggableObject]) -> None: ...
    def pick(self, xy: tuple[float, float]) -> DraggableObject | None: ...
    def render(self, frame: NDArray[np.uint8]) -> None: ...
```

Note: `Rect` is needed by both `ui` and `content`. Move it to `common/types.py` in Phase 0 so the two packages
stay independent.

## Requirements

- [ ] Load and display an image fitted to the board, zoom in/out around a point, return to the original view
- [ ] Zoom without leaving the image bounds; keep image quality acceptable (bilinear resize)
- [ ] A short, coherent lesson sequence: menu, text page, image page, drawing/annotation, navigation (needed for the demo)
- [ ] Draggable object (pick on click, move with the pointer, drop on next click)
- [ ] Sample images and lesson content stored in `assets/`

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
