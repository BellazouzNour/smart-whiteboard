# Subsystem: Application Core

## Responsibility

Wire all subsystems together: configuration, application state machine (which screen is active), main loop,
dev-mode tools (mouse as pointer, keyboard as remote), calibration flow, reset. The only package allowed to import
the others.

Owner: **Interaction + integration** | Package: `src/whiteboard/app/` | Depends on: all | Used by: entry point `python -m whiteboard`

## Interface

```python
@dataclass(frozen=True)
class AppConfig:
    mode: str = "dev"                           # "dev" | "demo"
    board: BoardSpec = BoardSpec()
    camera: CameraConfig = CameraConfig()
    hand_tracker: HandTrackerConfig = HandTrackerConfig()
    filter: FilterConfig = FilterConfig()
    bindings: KeyBindings = KeyBindings()
    render: RenderConfig = RenderConfig()

def load_config(default_path: str = "config/default.yaml",
                local_path: str = "config/local.yaml") -> AppConfig:
    """Default file, overridden by local file if it exists."""

class AppState(Enum):
    CALIBRATION = "calibration"
    MENU = "menu"
    DRAWING = "drawing"
    IMAGE = "image"
    LESSON = "lesson"

class PointerSource(Protocol):
    def sample(self) -> PointerSample: ...

class MousePointerSource:                       # dev: pointer = mouse over the window
    def __init__(self, window_name: str, board: BoardSpec) -> None: ...
    def sample(self) -> PointerSample: ...

class CameraPointerSource:                      # demo: camera -> hand tracking -> mapping
    def __init__(self, source: FrameSource, hand_tracker: HandTracker,
                 pointer_tracker: PointerTracker) -> None: ...
    def sample(self) -> PointerSample: ...

class Application:
    def __init__(self, config: AppConfig) -> None: ...
    def run(self) -> None:                      # loop until quit
        ...
    def step(self) -> None:                     # one iteration of the main loop (testable)
        ...
    def apply(self, actions: list[str]) -> None:
        """Interpret UI actions: 'goto:draw', 'pen:red', 'zoom:in', 'menu:home', 'app:reset', ..."""

def main() -> None: ...
```

## Requirements

- [ ] Application starts from its GUI (no command-line knowledge needed during the demo)
- [ ] `dev` mode working first (mouse + 2 keys + window): **first deliverable, unblocks the Interface owner**
- [ ] Switching to `demo` mode is a config change only
- [ ] Calibration screen reachable from the menu, last calibration reloaded at start
- [ ] Always-available home and reset actions; no crash when the pointer is lost
- [ ] Action names documented in one table (shared with `ui`)

## Dev vs demo

The only place where the mode is read. At start-up `Application` builds `MousePointerSource` + `WindowKeyboardInput` in `dev`, or `CameraPointerSource` + `GlobalKeyListener` in `demo`. The loop `step()` is the same in both.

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
