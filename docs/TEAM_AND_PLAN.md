# Team organisation and plan

## 1. Ownership

| Person | Role | Subsystems | Why this grouping |
|--------|------|-----------|-------------------|
| `Hamzaoui Yousra` | Perception | 01 camera, 02 hand tracking | both work on the camera image, same test data (recordings) |
| `Acherouf Kebir Sarah` | Geometry | 03 calibration, 04 mapping | both are about image->board geometry and pointer stability |
| `Bellazouz Nour el imane` | Interaction + integration | 05 input, 06 drawing, 10 app | clicks and drawing are one interaction chain; owns start-up and dev tools |
| `Baali Sarah` | Interface + content | 07 display, 08 ui, 09 content | everything the audience sees on the board |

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


## 3. Adapting from dev to demo (Phase 3 checklist)

- [ ] Replace keyboard keys by the two real remote codes (fill `docs/remote_keycodes.md`)
- [ ] Switch input backend to a global listener (the projector window must not need focus)
- [ ] Fullscreen on the projector monitor, correct resolution = `BoardSpec`
- [ ] Lens calibration once per camera/resolution/zoom: `python demo/calibrate_camera.py`
- [ ] Board + projector calibration at each installation: `python demo/calibrate_projector.py` (ENTER = accept, ESC = reject); then check the yellow frame on the board edges
- [ ] Redo the board calibration after any camera, board or projector movement, and after any new lens calibration
- [ ] Test the emergency options: `--manual-corners`, `--wall`, `WHITEBOARD_WARP=opencv`
- [ ] Re-check hand tracking (fps, jitter, lost-hand cases) under projected light and room lighting

## 4. Report outline (about 8 pages, English) and who writes what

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
