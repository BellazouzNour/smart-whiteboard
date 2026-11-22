# Team organisation and plan

## 1. Ownership

| Person | Role | Subsystems | Why this grouping |
|--------|------|-----------|-------------------|
| `<Name 1>` | Perception | 01 camera, 02 hand tracking | both work on the camera image, same test data (recordings) |
| `<Name 2>` | Geometry | 03 calibration, 04 mapping | both are about image->board geometry and pointer stability |
| `<Name 3>` | Interaction + integration | 05 input, 06 drawing, 10 app | clicks and strokes are one interaction chain; owns the main loop and dev tools |
| `<Name 4>` | Interface + content | 07 rendering, 08 ui, 09 content | everything the audience sees on the board |

Balance: each person has one algorithm-heavy part and one lighter part, and each has report sections
(see section 5). Review pairs (cross-review in PRs): 1<->2, 3<->4.

## 2. Who unblocks whom (parallelisation)

| Dependency | How we avoid waiting |
|-----------|----------------------|
| Everyone needs the shared types | **Phase 0**: review `common/types.py` together (already written) |
| Interface people (4) need a pointer and clicks | Person 3 delivers `app` skeleton + mouse pointer + 2 keyboard keys first (Phase 0/1), 4 builds on it |
| Geometry (2) needs a camera image | Works from a still photo of the board and from synthetic homographies in tests |
| Hand tracking (1) needs hand videos | Person 1 records short videos of a hand pointing at the board on day 1 (`data/recordings/`), shared with everyone |
| Integration needs all of the above | Everyone codes against the interfaces in `docs/subsystems/`, wiring happens in Phase 2 |

## 3. Phases

| Phase | Dates (2026) | Goal | Mode |
|-------|--------------|------|------|
| 0. Setup | 20 to 22 Nov | repo ready, shared types frozen, interfaces reviewed, recordings made, `app` skeleton | - |
| 1. Parallel development | 23 to 29 Nov | each subsystem works alone with tests and a demo | `dev` (mouse, 2 keyboard keys, normal window) |
| 2. Integration | 30 Nov to 2 Dec | real camera + hand tracking + calibration, still keyboard and screen. **Early demo 2 Dec only if ready** | `dev` + camera |
| 3. Hardware adaptation | 3 to 5 Dec | projector fullscreen, real remote key codes, check hand tracking under projected light | `demo` |
| 4. Rehearsal and report | 6 to 8 Dec | full demo checklist x3 without touching code, report finalised | `demo` |
| Report due | 5 Dec (28 Nov if early demo) | PDF by email, 4 days before the demo | |
| Official demo | 9 Dec | | |

Write the report **during** phases 1 to 3, not at the end.

## 4. Adapting from dev to demo (Phase 3 checklist)

- [ ] Replace keyboard keys by the two real remote codes (fill `docs/remote_keycodes.md`)
- [ ] Switch input backend to a global listener (the projector window must not need focus)
- [ ] Fullscreen on the projector monitor, correct resolution = `BoardSpec`
- [ ] Re-run calibration with the projector on, check reprojection error at the 4 corners and the centre
- [ ] Re-check hand tracking (fps, jitter, lost-hand cases) under projected light and room lighting
- [ ] Save calibration to `data/calibration/` and test the "load last calibration" path

## 5. Report outline (about 8 pages, English) and who writes what

| Section | Writer |
|---------|--------|
| Introduction, objectives, system description | all, assembled by 3 |
| Hardware setup and software environment | 3 |
| Camera calibration, coordinate systems, image->board mapping | 2 |
| Hand tracking method, steps, limits, stabilisation | 1 |
| Remote-button detection, key codes, click mapping | 3 |
| Interface design: menus, drawing, image display, zoom | 4 (drawing part: 3) |
| Main algorithms, code excerpts, tests, results, limitations | each owner for their subsystems |

Each subsystem spec has a **Predefined functions** table: it is the raw material for the "justified use of
predefined functions" criterion.

## 6. Grading criteria to keep in sight

Correct geometric mapping and interaction, quality and completeness of features, understanding of algorithms and
justified use of predefined functions, code organisation, report quality, demonstration reliability.
