# Smart Interactive Whiteboard

Camera-based interactive whiteboard: the user's hand (tracked by the camera, used as a virtual mouse) and a two-button presentation remote
control projected teaching content (menus, free drawing, image display and zoom, lesson pages).

*USTHB, Computer Science, Computer Vision project 2026-2027 (Python + NumPy). Teacher: Dr. ABADA Lyes.*

## How it works

```
Camera frame -> Hand tracking -> Image -> board coordinates -> Remote key event -> Click at pointer -> Update projected interface
   (01)            (02)                 (03 + 04)                    (05)                 (05 + 08)            (06, 07, 09, 10)
```

The pointer is updated on every frame. A remote button press produces a left or right click
at the current pointer position. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Team and ownership

Each person owns a group of **related** subsystems. Replace the names below.

| Person | Role | Subsystems |
|--------|------|-----------|
| `Hamzaoui Yousra` | Perception | 01 camera, 02 hand tracking |
| `Acherouf Kebir Sarah` | Geometry | 03 calibration, 04 mapping |
| `Bellazouz Nour el imane` | Interaction + integration | 05 input, 06 drawing, 10 app |
| `Baali Sarah` | Interface + content | 07 rendering, 08 ui, 09 content |

Details, dependencies and the day-by-day plan: [docs/TEAM_AND_PLAN.md](docs/TEAM_AND_PLAN.md).

## Project structure

```
smart-whiteboard/
├── README.md  CONTRIBUTING.md  requirements*.txt  pytest.ini  .gitignore
├── config/default.yaml          # default settings (override in config/local.yaml)
├── docs/
│   ├── ARCHITECTURE.md          # pipeline, coordinate systems, shared types, rules
│   ├── TEAM_AND_PLAN.md         # ownership, phases, deadlines, report outline
│   ├── remote_keycodes.md       # observed remote key codes (required deliverable)
│   └── subsystems/              # one spec per subsystem (01_camera.md ... 10_app.md)
├── src/whiteboard/              # one package per subsystem + common/
├── tests/                       # pytest, mirrors src/
├── demo/                        # small runnable demos per subsystem
├── scripts/                     # helper scripts (e.g. identify remote key codes)
├── assets/                      # images and lesson content used by the app
└── data/                        # calibration files and recordings (git-ignored)
```

## Quick start

```bash
python -m venv .venv                 # Python 3.11 or 3.12 recommended (MediaPipe wheels)
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pip install -e .                     # makes `whiteboard` importable (src layout)
pytest                               # run the tests
python -m whiteboard                 # start the app
```

## Run modes

| | `dev` (first phase) | `demo` (final) |
|---|---|---|
| Pointer | mouse (or recorded video) | hand tracked by the camera |
| Clicks | two keyboard keys (`n` / `p`) | two remote buttons |
| Output | normal window | projector, fullscreen |
| Calibration | skipped (identity mapping) | required |

Switch with `mode:` in `config/default.yaml` (or `config/local.yaml`).

## Calibration and demo

```bash
python demo/calibrate_camera.py --save-pattern   # once: prints data/calibration/chessboard_9x6.png, print it
python demo/calibrate_camera.py                  # once per camera: lens calibration (SPACE, then c)
python demo/calibrate_projector.py --projector-x 1920   # board + projector, ENTER = accept, ESC = reject
python demo/calibrate_projector.py --board-only         # no projector: camera -> board only
python -m whiteboard --mode demo                         # camera + remote + projector
python -m whiteboard --mode demo --no-projector --input keyboard   # demo on a laptop
```

The same steps can be run from the Settings page of the application. Details: [03_calibration.md](docs/subsystems/03_calibration.md).

## Documentation index

| # | Subsystem | Owner role | Spec |
|---|-----------|-----------|------|
| 01 | Camera acquisition | Perception | [01_camera.md](docs/subsystems/01_camera.md) |
| 02 | Hand tracking | Perception | [02_hand_tracking.md](docs/subsystems/02_hand_tracking.md) |
| 03 | Calibration | Geometry | [03_calibration.md](docs/subsystems/03_calibration.md) |
| 04 | Mapping and pointer tracking | Geometry | [04_mapping.md](docs/subsystems/04_mapping.md) |
| 05 | Input (remote / keyboard) | Interaction | [05_input.md](docs/subsystems/05_input.md) |
| 06 | Drawing | Interaction | [06_drawing.md](docs/subsystems/06_drawing.md) |
| 07 | Rendering | Interface | [07_rendering.md](docs/subsystems/07_rendering.md) |
| 08 | UI and menus | Interface | [08_ui.md](docs/subsystems/08_ui.md) |
| 09 | Content (image, zoom, lesson) | Interface | [09_content.md](docs/subsystems/09_content.md) |
| 10 | Application core | Interaction | [10_app.md](docs/subsystems/10_app.md) |

## Key dates

| Date | Event |
|------|-------|
| 2 Dec 2026 | Early demo (optional, about +2 points). Report due 4 days before: 28 Nov |
| 9 Dec 2026 | Official demo. Report (PDF, by email) due 5 Dec |
| 16 Dec 2026 | Fallback demo (about -2 points) |

## Demo checklist (from the project statement)

- [ ] Calibration
- [ ] Pointer tracking (hand)
- [ ] Both remote buttons (left / right click)
- [ ] Menu navigation (main menu + at least one submenu)
- [ ] Free drawing (clear, at least 2 colours or thicknesses)
- [ ] Image display and zoom
- [ ] Coherent lesson sequence, visible pointer, return to main menu, reset
- [ ] Application starts from its GUI, no code change during the demo

## Submission

One archive named after the team members, containing the commented source, config files and the report PDF.
