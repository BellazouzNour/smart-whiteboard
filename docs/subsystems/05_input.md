# Subsystem: Input (Remote and Keyboard)

## Responsibility

Read the two remote buttons (Previous / Next) as key events and turn them into left/right `ClickEvent`s at the
current pointer position. In `dev` mode, two keyboard keys replace the remote.

Owner: **Interaction** | Package: `src/whiteboard/input/` | Depends on: `common` | Used by: `app`

## Interface

```python
@dataclass(frozen=True)
class RawKeyEvent:
    key: str | int                   # key name or code as reported by the backend
    pressed: bool                    # True = key down
    timestamp: float

@dataclass(frozen=True)
class KeyBindings:
    left_click: str | int = "n"      # dev default; Next button in the final version
    right_click: str | int = "p"     # dev default; Previous button in the final version
    debounce_s: float = 0.15

class InputSource(Protocol):
    def poll(self) -> list[RawKeyEvent]:
        """Return the events since the last call (non-blocking)."""
    def close(self) -> None: ...

class WindowKeyboardInput:           # dev: keys fed by app (app owns the single cv2.waitKey call)
    def feed(self, code: int) -> None: ...   # raw value returned by cv2.waitKey
    def poll(self) -> list[RawKeyEvent]: ...
    def close(self) -> None: ...

def normalize_key(key: str | int) -> str:    # "N" / 110 -> "n"
    ...

class GlobalKeyListener:             # final: works even if the window has no focus (pynput)
    def __init__(self) -> None: ...
    def poll(self) -> list[RawKeyEvent]: ...
    def close(self) -> None: ...

class ClickGenerator:
    def __init__(self, bindings: KeyBindings | None = None) -> None: ...
    def translate(self, event: RawKeyEvent, pointer: PointerSample) -> ClickEvent | None:
        """None if the key is not bound, is a key-up, is debounced, or no pointer position exists."""
```

## Requirements

- [ ] Identify the real key codes of the remote and document them in `docs/remote_keycodes.md`
- [ ] Helper script `scripts/identify_remote_keys.py` that prints every key event
- [ ] Global listener usable with the projector window unfocused
- [ ] Debounce / auto-repeat handling
- [ ] Switching dev keys -> remote codes is a config change only, no code edit

## Dev vs demo

Both modes, two implementations: `WindowKeyboardInput` in `dev` (keys read from the display window), `GlobalKeyListener` in `demo` (remote, works without window focus). `app` picks one at start-up; `ClickGenerator` is the same in both.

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
