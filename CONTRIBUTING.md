# Contributing

Four people, ten subsystems, three weeks. These rules keep us fast and avoid merge pain.

## 1. Golden rules

1. **Own your subsystems, respect the interfaces.** Each subsystem has a spec in `docs/subsystems/`.
   The `Interface` block at the top of each spec is a contract with the other members.
2. **Changing an interface = update the spec first** (small PR), then tell the team, then change the code.
3. **Everything must run in `dev` mode** (mouse + 2 keyboard keys + normal window). No camera, no projector,
   no remote needed to test your work.
4. **Implement the basics ourselves.** Smoothing, homography, perspective warp, line drawing and resizing are written with NumPy.
   Hand tracking uses a library (MediaPipe), as allowed by the teacher. Any library or OpenCV function used for
   processing or geometry must be listed in the "Predefined functions" table of the subsystem spec, with the
   reason. We must be able to explain it at the demo.

## 2. Git workflow

- `main` is always runnable. Never push directly to `main`.
- One branch per task: `<subsystem>/<short-description>`, e.g. `mapping/ema-filter`.
- Small commits, imperative messages: `mapping: add ema filter`.
- Open a Pull Request, have **one other member** review it, then squash-merge.
- Rebase on `main` before opening the PR. Merge `main` into your branch daily during integration phases.

## 3. Code style

- Python 3.10+, type hints everywhere, one docstring per public function/class.
- Comments and docstrings in **English** (the report is in English too).
- Pure functions for algorithms (no I/O, no globals); classes only to hold state.
- Format and lint with `ruff check .` and `ruff format .` before each PR.
- No magic numbers: put tunable values in a `*Config` dataclass or `config/default.yaml`.

## 4. Tests

- `pytest` from the repository root. Tests live in `tests/` and mirror `src/whiteboard/`.
- Every algorithm gets at least: one normal case, one edge case, one failure case.
- Tests must not need hardware. Use recorded videos and hand-made stubs instead of the camera.

## 5. Per-subsystem definition of done

- [ ] Interface in the spec is implemented as written
- [ ] Spec sections filled (algorithm, config, degenerate cases, tests)
- [ ] Unit tests pass
- [ ] A small runnable demo in `demo/`
- [ ] Integrated and working in `dev` mode, then in `demo` mode
- [ ] Section of the report written (see `docs/TEAM_AND_PLAN.md`)

## 6. Hardware data

Calibration files and recordings are machine-specific and git-ignored (`data/`). Share recordings through the
team drive, not git.
