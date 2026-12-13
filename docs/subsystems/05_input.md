# Subsystem: Input (Remote and Keyboard)

## Responsibility

Read the two remote buttons (Previous / Next) as key events and turn them into left/right `ClickEvent`s at the
current pointer position. In `dev` mode, two keyboard keys replace the remote.

Owner: **Interaction** | Package: `src/whiteboard/input/` | Depends on: `common` | Used by: `app`

## Interface

```python
@dataclass(frozen=True)
class RawKeyEvent:
    key: str | int                   # key name or code, as reported by the backend
    pressed: bool                    # True = key down, False = key up
    timestamp: float                 # seconds, monotonic clock

@dataclass(frozen=True)
class KeyBindings:
    left_click: str | int = "n"      # dev default; the remote uses key names (docs/remote_keycodes.md)
    right_click: str | int = "p"     # dev default
    debounce_s: float = 0.15         # two key-downs of the same button closer than this = bounce

def normalize_key(key: str | int) -> str:
    """Same vocabulary for every backend: a lowercase string. 110 -> "n", "N" -> "n", 27 -> "code_27"."""

class InputSource(Protocol):
    def poll(self) -> list[RawKeyEvent]:
        """Return the events since the last call (non-blocking)."""
    def close(self) -> None: ...

class WindowKeyboardInput:           # dev: keys of the display window
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None: ...
    def feed(self, code: int) -> None:
        """`code` is the value returned by cv2.waitKey (-1 = no key). `app` calls waitKey once per
        frame and passes the result here. Queues a key-down AND a key-up (waitKey never reports key-up)."""
    def poll(self) -> list[RawKeyEvent]: ...
    def close(self) -> None: ...

def pynput_key_to_name(key: Any) -> str:
    """pynput key -> name used in KeyBindings: Key.page_down -> "page_down", KeyCode "N" -> "n",
    anything else -> "vk_<virtual key code>"."""

class GlobalKeyListener:             # demo: the remote, works even without window focus
    def __init__(self, clock: Callable[[], float] = time.monotonic,
                 listener_factory: Callable[..., Any] | None = None) -> None:
        """Starts a pynput listener in its own thread. pynput is imported here, not at module level."""
    def poll(self) -> list[RawKeyEvent]: ...
    def close(self) -> None: ...

class ClickGenerator:
    def __init__(self, bindings: KeyBindings | None = None) -> None: ...
    def translate(self, event: RawKeyEvent, pointer: PointerSample) -> ClickEvent | None:
        """None if: key not bound, key-up, auto-repeat, bounce, or no pointer position yet."""
```


### How `ClickGenerator` decides

1. **Auto-repeat**: a key-down on a button that is still held (no key-up since the last key-down) is ignored.
   If more than 1.5 s pass without any event, the key-up is considered lost and the next key-down counts as
   a new press (safety, so the remote can never stay blocked).
2. **Bounce**: two key-downs of the same button closer than `debounce_s` give one click.
3. **No pointer yet**: if the hand was never seen (`board_xy` is `None`), there is no click.
4. **Hand lost**: `pointer.board_xy` keeps the last known position, but it is only used if the hand was seen
   less than `MAX_POINTER_AGE_S` (0.6 s) ago (plus hold_s du tracker). It covers a finger that hides the hand while pressing the
   button; a press long after the hand left the camera view does nothing (the pointer ring is hidden then).
   `app` calls `ClickGenerator.observe(pointer)` once per loop iteration to keep this time up to date.
The click position is `pointer.board_xy`.



## Requirements

- [x] Identify the real key codes of the remote and document them in `docs/remote_keycodes.md`
- [x] Helper script `scripts/identify_remote_keys.py` that prints every key event
- [x] Global listener usable with the projector window unfocused
- [x] Debounce and auto-repeat handling (based on the missing key-up, tested with the measured remote timeline)
- [x] Switching dev keys -> remote keys is a config change only, no code edit (needs `app` to build `KeyBindings` from the config)

## Dev vs demo

In `dev`, the keys `n` / `p` are read by the Qt window: `app/qt_bridge.py` turns them into `RawKeyEvent`s.
In `demo`, `GlobalKeyListener` reads the remote, even without window focus. `ClickGenerator` is the same in both.
`qt_bridge` then delivers each `ClickEvent` to the interface as a Qt mouse click at the pointer position
(with a context-menu event for a right click). The interface has no text field that needs the computer
keyboard: typing uses the virtual keyboard. `q` closes the application.


## Predefined functions used (justification)

| Function | Why we use it | Reimplemented ourselves? |
|----------|---------------|--------------------------|
| `pynput.keyboard.Listener` | receives the keys of the whole system, even when our window has no focus. It needs OS-level hooks, different on each system | No |
| `queue.SimpleQueue` | thread-safe hand-over between the pynput thread and the main loop | No |

## Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| `KeyBindings.left_click` | `"n"` | key name for the left click (dev). `"page_down"` for the remote (Next) |
| `KeyBindings.right_click` | `"p"` | key name for the right click (dev). `"page_up"` for the remote (Previous) |
| `KeyBindings.debounce_s` | `0.15` | minimum delay between two key-downs of the same button |
| `_REPEAT_TIMEOUT_S` | `1.5` | internal constant: silence after which a lost key-up is assumed |

## Degenerate cases (what actually happens)

| Case | Result |
|------|--------|
| Key not bound | `translate` returns `None` |
| Key-up | `None`, the button is released |
| Button held (auto-repeat) | one click only |
| Key-up lost, button pressed again after 1.5 s | counts as a new press |
| Pointer position never known | `None`, no click |
| An exception while reading a key in the listener | logged and ignored, the listener keeps running |
| `cv2.waitKey` returns -1 | `feed` ignores it |

## Testing

| Function | Planned tests | Status |
|----------|---------------|--------|
| `ClickGenerator` | left/right click, unbound key, key-up, no pointer, bounce, per-button debounce, quick double tap, held key, measured remote timeline, lost key-up, key normalisation, custom bindings (16) | done |
| `WindowKeyboardInput` | press then release, no key, high bits masked, close (4) | done |
| `GlobalKeyListener` | key naming (3), start/stop, press/release order, empty poll, unreadable key, remote keys to clicks (8) | done |
