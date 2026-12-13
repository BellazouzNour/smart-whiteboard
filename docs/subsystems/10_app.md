# Subsystem: Application Core

## Responsibility
Configuration, start-up, and the link between camera, remote and interface.

Owner: **Interaction + integration** | Package: `src/whiteboard/app/` | Entry point: `python -m whiteboard`

## Files
| File | Role |
|------|------|
| `config.py` | `AppConfig`, `load_config` (`default.yaml` then `local.yaml`) |
| `qt_app.py` | main window, calibration from Settings, command line |
| `qt_bridge.py` | pointer, clicks and projector output |
| `startup.py` | command line overrides, choice of the key source |
| `demo_sources.py`, `camera_pointer.py`, `background_pointer.py` | camera -> hand -> mapping, in a thread loads and checks the calibrations (lens fingerprint, same calibration for board and projector), straightens the camera|
| pointer.py | PointerSource interface and DemoSetupError |

## Options
`--mode dev|demo`, `--input keyboard|remote`, `--no-projector`, `--windowed`

## Dev vs demo
`dev`: the mouse is the pointer, `n` / `p` are the clicks. `demo`: hand pointer, remote, projector.

## Main loop
Every 16 ms: read the latest pointer sample (never blocking), move the pointer overlay, translate key events
into clicks. Clicks are delivered just after, so that a dialog never freezes the pointer.

## Degenerate cases
| Case | Result |
|------|--------|
| No camera or calibration | error message, mouse pointer stays |
| Camera stops | status message in Settings |
| Camera cannot be released | process exits without waiting |
| Lens correction changed since the board calibration | the application refuses to start, asks for a new calibration |
| Calibration rejected on the yellow frame (exit code 3) | status "Calibration rejected: nothing saved", no error box |

## Testing
`tests/app/`.