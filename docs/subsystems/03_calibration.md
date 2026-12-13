# Subsystem: Calibration

## Responsibility

Know exactly where the board is in the camera image, so that a camera pixel can be turned into a point of the board
and the interface can be projected exactly on the board. There is ONE calibration chain, always in this order:

| Step | Script | Produces | When |
|------|--------|----------|------|
| 1. lens | `demo/calibrate_camera.py` | `data/calibration/camera.json` (K and distortion) | once per camera / resolution / zoom |
| 2. board + projector | `demo/calibrate_projector.py` | `board.json` (camera -> board) and `projector.json` (camera -> projector) | at every installation |
| 2 bis. board only | `demo/calibrate_projector.py --board-only` | `board.json` | no projector (laptop tests) |

`demo/calibrate_projector.py` is the only producer of `board.json`. The detector is `find_board_quad`
(`projector_calibration/core.py`). The lens fingerprint (`lens_id`) is stored in `board.json` and checked at start-up:
if the lens correction changed, the application refuses to start and asks for a new calibration.

Two options help when the automatic detection is not possible:

- `--manual-corners`: the board is not detected, the user clicks its 4 corners on a camera image (this window also
  opens by itself if the automatic detection fails; `--no-manual-fallback` disables that).
- `--wall`: no board at all, the work area is the whole projected image. It is meant for a bare wall, or for a
  projector smaller than the physical board.

Both still go through the projector chessboard, the closed-loop validation and the yellow frame check: nothing is
saved before the user accepts.

Owner: **Geometry** | Packages: `src/whiteboard/calibration/` (homography, lens, files) and
`src/whiteboard/projector_calibration/` (automatic procedure) | Used by: `mapping`, `app`

## Coordinate systems

| System | Unit | Origin / axes |
|--------|------|---------------|
| camera | pixels of the (straightened) image | top-left, x right, y down |
| board | interface pixels, size `BoardSpec` (1280 x 720) | top-left corner of the board, x right, y down |
| projector | pixels of the image sent to the projector | top-left, x right, y down |

Pixel convention: a coordinate is the INDEX of a pixel, so the last pixel of the board is (W-1, H-1) = (1279, 719),
not (W, H). Board corners, homographies, validation points and the projector pre-warp all use it. A projector
calibration file written with another convention is refused (`projector.json`, version 2).

The board is a plane, so camera -> board is ONE 3x3 matrix `H` (homography): `p_board ~ H p_camera` in homogeneous
coordinates. The 4 corners of the board (TL, TR, BR, BL) are enough to estimate it.

## Interface

```python
@dataclass(frozen=True)
class CalibrationResult:                     # camera -> board (whiteboard.calibration)
    homography: FloatArray                   # (3, 3), image -> board
    image_corners: FloatArray                # (4, 2) order: TL, TR, BR, BL
    board: BoardSpec
    reprojection_error: float                # board units, mean over 9 validation points
    created_at: str                          # ISO date
    image_size: tuple[int, int] | None       # (width, height) of the camera during calibration
    detection_confidence: float
    lens: str                                # fingerprint of the lens correction ("none" if no camera.json)

def estimate_homography(src_pts, dst_pts) -> FloatArray      # Hartley-normalised DLT + SVD
def apply_homography(H, pts) -> FloatArray                   # (N, 2) -> (N, 2), homogeneous division
def reprojection_error(H, src_pts, dst_pts) -> float
def board_corners(board: BoardSpec) -> FloatArray            # TL, TR, BR, BL in board units
def build_calibration(image_corners, board, image_size=None, confidence=1.0, lens="none") -> CalibrationResult
def save_calibration(result, path) -> None
def load_calibration(path) -> CalibrationResult
```

`whiteboard.projector_calibration` has its own `CalibrationResult` (camera -> projector, with the validation metrics).
It is exported as `ProjectorCalibrationResult` to avoid confusion.

## Algorithm

1. **Lens** (`calibrate_camera.py`): at least 10 views of a printed 9 x 6 chessboard are taken in different poses.
   `calibrateCamera` (Zhang's method) estimates K (focal lengths, optical centre) and the radial distortion k1, k2.
   The result is refused if the RMS reprojection error is above 1.5 px. Every camera frame is then straightened with a
   lookup table computed once (`initUndistortRectifyMap` + `remap`), BEFORE any detection or mapping.
2. **Board corners** (`find_board_quad`): grey image, Gaussian blur, binary image (Canny edges, or Otsu threshold in both
   polarities), contours, polygon approximation, keep convex 4-sided shapes with plausible area (10 % to 97 % of the
   image) and angles (60 to 120 degrees), keep the largest, order the corners (TL: smallest x+y, BR: largest x+y,
   TR: smallest y-x, BL: largest y-x). The corners are then refined to sub-pixel: one line is fitted per side
   (total least squares, outliers trimmed) and each corner is the intersection of two lines (cross products in
   homogeneous coordinates). `StableQuad` accepts a detection only when the last 15 frames agree within 3 px
   (median of the 15).
3. **Homography** (`estimate_homography`, written by hand): the points are normalised (centroid at the origin, mean
   distance sqrt(2)); each pair gives 2 rows of the matrix A of the Direct Linear Transform; `H` is the last row of
   `Vh` of the SVD of A (null space); then the normalisation is undone and `H[2,2]` is set to 1.
4. **Validation of the board** (`build_calibration`): corners convex and in order TL, TR, BR, BL; `H` estimated;
   9 board points (corners, centre, edge middles) are sent to the image with `H^-1` and back with `H`: the mean
   round-trip error must be below 2 % of the board size. `load_calibration` recomputes `H` from the stored corners and
   refuses a file whose matrix does not match.
5. **Projector** (`AutoCalibrator`): a chessboard and its inverse are projected; the difference image cancels the
   room light; the corners give the homography camera -> projector. 9 dots are then projected at known board
   positions, the camera finds them, they are mapped back to the board and compared (closed-loop validation).
6. **Human check**: a yellow frame is projected at the board edges. ENTER = accept and save, ESC = reject (nothing is
   written). Both files are written together, only after the acceptance.


## Predefined functions used (justification)

| Function | Why we use it | Reimplemented ourselves? |
|----------|---------------|--------------------------|
| `cv2.findChessboardCorners` / `findChessboardCornersSB` + `cornerSubPix` | find the inner corners of a chessboard with sub-pixel precision (lens and projector calibration) | No |
| `cv2.calibrateCamera` | Zhang's method for K and distortion: a non-linear optimisation out of scope | No |
| `cv2.getOptimalNewCameraMatrix`, `initUndistortRectifyMap`, `remap` | build the straightening table once and apply it to each frame | No |
| `cv2.GaussianBlur`, `Canny`, `threshold` (Otsu), `dilate` | noise reduction, edges and binary image for the board search | No |
| `cv2.findContours`, `approxPolyDP`, `isContourConvex`, `arcLength` | contours and 4-corner polygon of the board | No |
| `cv2.warpPerspective` | optional fast backend of the projector pre-warp (`WHITEBOARD_WARP=opencv`) | The default backend is our own NumPy warp |
| `np.linalg.svd`, `np.linalg.inv` | null space of the DLT matrix, inverse of `H` | No |
| Homography (DLT + Hartley normalisation), apply, corner ordering, polygon area, line fitting and intersection, reprojection error, resize | the core of the geometry | **Yes** |

## Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| `calibration.board_file` | `data/calibration/board.json` | camera -> board, read by the pointer |
| `calibration.projector_file` | `data/calibration/projector.json` | pre-warp of the interface; `null` = no pre-warp |
| `calibration.intrinsics_file` | `data/calibration/camera.json` | lens correction; `null` or missing = no correction |
| `calibration.wall_mode` | `false` | the work area is the whole projected image (no board detection) |
| `CalibrationLimits.max_proj_reproj_px` | 2.0 | chessboard fit, projector pixels |
| `CalibrationLimits.max_roundtrip_error` | 0.5 | board units |
| `CalibrationLimits.max_dot_mean_error` / `max_dot_error` | 6.0 / 12.0 | closed-loop error, board units |
| `MAX_RMS_PX` (lens) | 1.5 | above this the lens calibration is refused |
| WHITEBOARD_WARP (environment) | numpy | "opencv" switches the projector pre-warp to cv2.warpPerspective if the PC is too slow |

## Degenerate cases (what actually happens)

| Case | Result |
|------|--------|
| Board not found / not stable | the procedure stops at step "board", nothing is saved; `--manual-corners` lets the user click the 4 corners |
| Corners collinear, crossed or not in order | `build_calibration` raises `ValueError` |
| Projector does not cover the whole board, or a limit above is exceeded | calibration refused, the message says which check failed |
| User presses ESC on the yellow frame | nothing is saved (exit code 3) |
| Camera resolution different from the calibration | the application refuses to start, asks for a new calibration |
| Lens correction changed since the board calibration | the application refuses to start (`lens` fingerprint) |
| `board.json` and `projector.json` from two different calibrations | refused (board corners differ by more than 2 px) |
| Corrupted or edited file | refused at loading |
| Clicked corners aligned, identical or implausible | refused at "board" step, nothing saved |
| Wall mode and part of the projection outside the camera view | refused at "projector" step |

## Testing

No hardware needed: a simulated camera + projector rig is used (`tests/projector_calibration/simulated_rig.py`).

| Function | Tests | Status |
|----------|-------|--------|
| homography, round trip, file save / load | `tests/calibration_test/test_geometry.py` | done |
| lens calibration, straightening | `tests/calibration_test/test_intrinsics.py` | done |
| board detection, stabilisation, whole automatic procedure | `tests/projector_calibration/` | done |
| calibration checks at start-up of demo mode | `tests/app/test_demo_sources.py` | done |
| manual corners, wall mode, own NumPy warp vs OpenCV | `tests/projector_calibration/test_projector_calibration.py` | done |
