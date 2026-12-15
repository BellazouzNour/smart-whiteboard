"""Automatic projector calibration (camera -> projector). Needs the camera AND the projector.

Run from the repository root:
    python demo/calibrate_projector.py --projector-x 1920     # projector = screen to the right
    python demo/calibrate_projector.py --windowed             # try on one screen, no full screen
    python demo/calibrate_projector.py --board-only           # NO projector: camera -> board only (board.json)

No click, no manual choice:
    step 1  projector black      -> finds the 4 corners of the physical board
    step 2  projected chessboard -> camera -> projector mapping
    step 3  projected dots       -> closed-loop validation
If every step passes, a yellow frame is projected so you can CHECK BY EYE that it fills the board.
ENTER = accept and write projector.json + board.json    ESC = reject, nothing is written
If a step fails nothing is written and the message says which step failed.

Before running: the whole board and the whole projection are in the camera view, camera and board do not
move, dim the room lights if the projection is faint.
"""
import argparse
import logging
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, "src")
from whiteboard.calibration import (
    build_calibration,
    pick_board_corners,
    save_calibration,
    DEFAULT_INTRINSICS_PATH,
    IntrinsicsError,
    wrap_with_intrinsics,
    lens_id,
)
from whiteboard.camera import CameraConfig, OpenCVCamera
from whiteboard.common.types import BoardSpec
from whiteboard.projector_calibration import (
    DEFAULT_CALIBRATION_PATH,
    AutoCalibrationConfig,
    AutoCalibrator,
    CalibrationStep,
    ProjectorWindow,
    save_projector_calibration,
    warp_for_projector,
)
from whiteboard.projector_calibration.core import StableQuad, find_board_quad


EXIT_REJECTED = 3  # the user refused the yellow frame (2 is used by argparse)


def parse_size(text: str) -> tuple[int, int]:
    w, h = text.lower().split("x")
    return int(w), int(h)


def alignment_interface(spec: BoardSpec) -> np.ndarray:
    """Test interface in BOARD coordinates: frame, diagonals, crosses at the corners."""
    img = np.full((spec.height, spec.width, 3), 40, np.uint8)
    cv2.rectangle(img, (0, 0), (spec.width - 1, spec.height - 1), (0, 255, 255), 10)
    cv2.line(img, (0, 0), (spec.width - 1, spec.height - 1), (255, 255, 255), 2)
    cv2.line(img, (spec.width - 1, 0), (0, spec.height - 1), (255, 255, 255), 2)
    for x in (60, spec.width - 60):
        for y in (60, spec.height - 60):
            cv2.drawMarker(img, (x, y), (0, 0, 255), cv2.MARKER_CROSS, 60, 4)
    cv2.putText(img, "calibration OK? the yellow frame must follow the board edges",
                (80, spec.height // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
    return img


def review_alignment(camera, display, result) -> bool:
    """Project the yellow frame and let the user judge it. True = accept, False = reject."""
    frame_img = warp_for_projector(alignment_interface(result.board_spec), result)
    quad = np.round(result.board_quad_cam).astype(np.int32).reshape(-1, 1, 2)
    while True:
        display.show(frame_img)
        frame = camera.read()
        if frame is None:
            return False  # camera lost: nobody could check, so nothing is accepted
        view = frame.image.copy()
        cv2.polylines(view, [quad], True, (0, 255, 0), 2)
        cv2.putText(view, "ENTER = accept and save  |  ESC = reject", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        cv2.imshow("projector calibration (camera view)", view)
        key = cv2.waitKey(1) & 0xFF
        if key in (13, 10):
            return True
        if key == 27:
            return False


def click_corners(camera, display, proj_size):
    """Light the board (white projection), freeze a frame, let the user click the 4 corners."""
    white = np.full((proj_size[1], proj_size[0], 3), 255, np.uint8)
    frame = None
    for _ in range(25):  # let the projector and the camera exposure settle
        display.show(white)
        frame = camera.read()
    if frame is None:
        return None
    return pick_board_corners(frame.image)


def board_only_calibration(camera, board: BoardSpec, intr, args) -> int:
    """camera -> board only (no projector): same detection, same lens handling, same file."""
    if args.manual_corners:
        for _ in range(10):  # let the camera exposure settle
            frame = camera.read()
        quad = pick_board_corners(frame.image) if frame is not None else None
    else:
        stable, quad = StableQuad(15, 3.0), None
        while True:
            frame = camera.read()
            if frame is None:
                break
            found = find_board_quad(frame.image)
            view = frame.image.copy()
            if found is not None:
                cv2.polylines(view, [np.round(found).astype(np.int32).reshape(-1, 1, 2)], True, (0, 255, 0), 2)
            cv2.putText(view, "SPACE = take the green outline  |  Q = quit", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            cv2.imshow("board calibration (camera view)", view)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord(" ") and found is not None:
                quad = found
                break
            quad = stable.push(found)
            if quad is not None:
                break
    if quad is None:
        print("No stable board found (or cancelled): nothing was saved.")
        print("Try --manual-corners to click the 4 corners.")
        return 1
    size = (frame.image.shape[1], frame.image.shape[0])
    calib = build_calibration(quad, board, size, lens=lens_id(intr))  # raises if invalid
    print(f"Board found. Mean validation error: {calib.reprojection_error:.4f} board units.")
    print("Visual check: the green quadrilateral must follow the board edges. ENTER = accept, ESC = reject.")
    shape = np.round(calib.image_corners).astype(np.int32).reshape(-1, 1, 2)
    while True:
        frame = camera.read()
        if frame is None:
            return 1
        view = frame.image.copy()
        cv2.polylines(view, [shape], True, (0, 255, 0), 2)
        cv2.putText(view, "ENTER = accept and save  |  ESC = reject", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        cv2.imshow("board calibration (camera view)", view)
        key = cv2.waitKey(1) & 0xFF
        if key in (13, 10):
            break
        if key == 27:
            print("Calibration rejected: nothing was saved.")
            return EXIT_REJECTED
    save_calibration(calib, args.board_out)
    print(f"Saved: {Path(args.board_out)}  (run the app with --no-projector)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--camera", default="0", help="webcam index (default 0)")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--board-width", type=int, default=1280)
    ap.add_argument("--board-height", type=int, default=720)
    ap.add_argument("--projector-size", default="1280x720", help="size of the image sent to the projector")
    ap.add_argument("--projector-x", type=int, default=0, help="x of the projector screen in the desktop")
    ap.add_argument("--projector-y", type=int, default=0)
    ap.add_argument("--windowed", action="store_true", help="do not use full screen (tests)")
    ap.add_argument("--manual-corners", action="store_true", help="click the 4 board corners instead of detecting them")
    ap.add_argument("--no-manual-fallback", action="store_true", help="do not offer the corner clicks when detection fails")
    ap.add_argument("--board-only", action="store_true", help="no projector: only camera -> board (writes board.json)")
    ap.add_argument("--wall", action="store_true", help="wall mode: the work area is the whole projected image")
    ap.add_argument("--intrinsics", default=DEFAULT_INTRINSICS_PATH, help="lens calibration file (if it exists)")
    ap.add_argument("--no-intrinsics", action="store_true", help="ignore the lens calibration")
    ap.add_argument("--out", default=DEFAULT_CALIBRATION_PATH)
    ap.add_argument("--board-out", default="data/calibration/board.json")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    proj_size = parse_size(args.projector_size)
    board = BoardSpec(args.board_width, args.board_height)
    source = int(args.camera) if args.camera.isdigit() else args.camera
    camera = OpenCVCamera(CameraConfig(source=source, width=args.width, height=args.height))
    intr = None
    if not args.no_intrinsics:
        try:
            camera, intr = wrap_with_intrinsics(camera, args.intrinsics)
        except IntrinsicsError as exc:
            camera.release()
            print(f"unusable lens calibration: {exc}\nRun demo/calibrate_camera.py again (or use --no-intrinsics).")
            return 1
        print("lens correction: " + (f"ON (RMS {intr.rms_px:.2f} px)" if intr else "OFF (no camera.json)"))
    if args.board_only:
        try:
            return board_only_calibration(camera, board, intr, args)
        finally:
            camera.release()
            cv2.destroyAllWindows()
    display = ProjectorWindow(proj_size, (args.projector_x, args.projector_y), fullscreen=not args.windowed)

    def preview(image, text):
        cv2.putText(image, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        cv2.imshow("projector calibration (camera view)", image)
        cv2.waitKey(1)

    try:
        cfg = AutoCalibrationConfig(projector_size=proj_size, board_spec=board, wall_mode=args.wall)
        calibrator = AutoCalibrator(camera, display, cfg, preview)
        manual_quad = None
        if args.manual_corners and not args.wall:
            manual_quad = click_corners(camera, display, proj_size)
            if manual_quad is None:
                print("Cancelled: nothing was saved.")
                return 1
        outcome = calibrator.run(manual_quad)
        if (not outcome.ok and outcome.failed_step is CalibrationStep.BOARD
                and manual_quad is None and not args.wall and not args.no_manual_fallback):
            print(f"\nAutomatic board detection failed: {outcome.message}\nClick the 4 corners of the board by hand.")
            manual_quad = click_corners(camera, display, proj_size)
            if manual_quad is not None:
                outcome = calibrator.run(manual_quad)
        if not outcome.ok:
            print(f"\nCALIBRATION REFUSED at {outcome.failed_step.value}:\n  {outcome.message}")
            print("Nothing was saved.")
            return 1

        res = outcome.result
        board_calib = build_calibration(res.board_quad_cam, board, res.camera_size,
                                        lens=lens_id(intr))   # raises if invalid
        print(f"\nAutomatic checks passed (attempt {outcome.attempts}).")
        for key, value in res.metrics.items():
            print(f"  {key:32s} {value:8.3f}")
        print(f"  {'chessboard fit (projector px)':32s} {res.proj_reproj_error_px:8.3f}")

        print("\nVisual check: the yellow frame must follow the physical board edges.")
        print("Click on the camera window, then ENTER = accept, ESC = reject.")
        if not review_alignment(camera, display, res):
            print("Calibration rejected: nothing was saved.")
            return EXIT_REJECTED

        save_projector_calibration(res, args.out)
        save_calibration(board_calib, args.board_out)
        print(f"Saved: {Path(args.out)}  and  {Path(args.board_out)}")
        return 0
    finally:
        camera.release()
        display.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    sys.exit(main())
