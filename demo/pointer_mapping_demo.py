"""Fingertip -> board coordinates, with the team's own mapping package (04).

Run from the repository root, AFTER a calibration exists:
    python demo/calibrate_projector.py --board-only    # camera -> board only, NO projector needed
    python demo/pointer_mapping_demo.py              # test on the laptop screen

    python demo/calibrate_projector.py --projector-x 1920     # with the projector (writes board.json too)
    python demo/pointer_mapping_demo.py --project --projector-x 1920

Windows: "camera" (hand, board outline, pointer) and "board" (the board coordinate system with the
mapped, filtered pointer). Check: touch the 4 corners of the board with your fingertip, you must read about
(0,0), (1279,0), (1279,719), (0,719) and (640,360) at the centre.
With --project the interface is pre-warped and projected: the red circle must appear UNDER the fingertip.
Keys: q quit, c clear the trail.

Without a valid calibration the demo refuses to start (the pointer stays disabled).
"""
import argparse
import sys
import time
from collections import deque

import cv2
import numpy as np

sys.path.insert(0, "src")
from whiteboard.calibration import (
    DEFAULT_INTRINSICS_PATH,
    lens_id,
    load_calibration,
    wrap_with_intrinsics,
)
from whiteboard.camera import CameraConfig, OpenCVCamera
from whiteboard.hand_tracking import HandTracker
from whiteboard.mapping import BoardMapper, PointerTracker


def board_canvas(width: int, height: int) -> np.ndarray:
    """The board coordinate system: a grid every 160 units with its coordinates."""
    img = np.full((height, width, 3), 235, np.uint8)
    for x in range(0, width, 160):
        cv2.line(img, (x, 0), (x, height), (200, 200, 200), 1)
        cv2.putText(img, str(x), (x + 4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (120, 120, 120), 1)
    for y in range(0, height, 160):
        cv2.line(img, (0, y), (width, y), (200, 200, 200), 1)
        cv2.putText(img, str(y), (4, y + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (120, 120, 120), 1)
    cv2.rectangle(img, (0, 0), (width - 1, height - 1), (0, 160, 0), 6)
    return img


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--calibration", default="data/calibration/board.json")
    ap.add_argument("--projector-calibration", default=None,
                    help="projector.json (default: the standard path, only used with --project)")
    ap.add_argument("--camera", default="0")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--project", action="store_true", help="project the pre-warped board image")
    ap.add_argument("--projector-x", type=int, default=0)
    ap.add_argument("--projector-y", type=int, default=0)
    ap.add_argument("--windowed", action="store_true")
    args = ap.parse_args(argv)

    # 1. no valid calibration -> no pointer
    try:
        calib = load_calibration(args.calibration)
    except FileNotFoundError:
        print(f"No calibration at {args.calibration}. Run demo/calibrate_projector.py (add --board-only without a projector).")
        return 2
    except (ValueError, KeyError) as exc:
        print(f"Calibration unusable: {exc}. Calibrate again.")
        return 2

    display, proj_calib = None, None
    if args.project:
        from whiteboard.projector_calibration import (
            DEFAULT_CALIBRATION_PATH,
            CalibrationError,
            ProjectorWindow,
            check_projection_quality,
            check_validation_metrics,
            load_projector_calibration,
        )
        try:
            proj_calib = load_projector_calibration(args.projector_calibration or DEFAULT_CALIBRATION_PATH)
        except (FileNotFoundError, CalibrationError) as exc:
            print(f"--project needs a valid projector calibration ({exc}). Run demo/calibrate_projector.py.")
            return 2
        reasons = check_projection_quality(proj_calib) + check_validation_metrics(proj_calib.metrics)
        if reasons:
            print("Projector calibration not validated: " + "; ".join(reasons))
            return 2
        display = ProjectorWindow(proj_calib.projector_size, (args.projector_x, args.projector_y),
                                  fullscreen=not args.windowed)
        from whiteboard.projector_calibration import warp_for_projector

    source = int(args.camera) if args.camera.isdigit() else args.camera
    camera = OpenCVCamera(CameraConfig(source=source, width=args.width, height=args.height))
    intr = None
    if calib.lens != "none":  # same correction as during the calibration
        camera, intr = wrap_with_intrinsics(camera, DEFAULT_INTRINSICS_PATH)
    if lens_id(intr) != calib.lens:
        print("The lens correction changed since the calibration: calibrate again.")
        camera.release()
        return 2
    tracker_hand = HandTracker()
    board = calib.board
    pointer = PointerTracker(BoardMapper(calib), board)
    trail: deque = deque(maxlen=60)
    base = board_canvas(board.width, board.height)
    checked, last_time = False, time.perf_counter()

    try:
        while True:
            frame = camera.read()
            if frame is None:
                break
            h, w = frame.image.shape[:2]
            if not checked:  # the mapping is only valid at the calibration resolution
                if calib.image_size is not None and tuple(calib.image_size) != (w, h):
                    print(f"Camera delivers {w}x{h} but the calibration was made at "
                          f"{calib.image_size[0]}x{calib.image_size[1]}: calibrate again.")
                    return 2
                checked = True

            detection = tracker_hand.track(frame.image, frame.timestamp)
            sample = pointer.update(detection, frame.timestamp)

            view = frame.image
            cv2.polylines(view, [np.round(calib.image_corners).astype(np.int32).reshape(-1, 1, 2)],
                          True, (0, 255, 0), 2)
            if detection.found:
                for x, y in detection.landmarks_px:
                    cv2.circle(view, (int(x), int(y)), 3, (0, 255, 0), -1)
            if sample.visible and sample.image_xy is not None:
                cv2.circle(view, (int(sample.image_xy[0]), int(sample.image_xy[1])), 10, (0, 0, 255), 2)
            now = time.perf_counter()
            fps, last_time = 1 / max(now - last_time, 1e-6), now
            status = "no pointer on the board" if not sample.visible else \
                f"board ({sample.board_xy[0]:.0f}, {sample.board_xy[1]:.0f})"
            cv2.putText(view, f"{fps:.0f} fps | {status}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                        (0, 255, 0), 2)
            cv2.imshow("camera", view)

            canvas = base.copy()
            if sample.visible and sample.board_xy is not None:
                p = (int(sample.board_xy[0]), int(sample.board_xy[1]))
                trail.append(p)
                if len(trail) > 1:
                    cv2.polylines(canvas, [np.array(trail, np.int32).reshape(-1, 1, 2)], False, (255, 120, 0), 3)
                cv2.circle(canvas, p, 16, (0, 0, 255), 3)
                cv2.putText(canvas, f"({p[0]}, {p[1]})", (p[0] + 22, p[1] - 12),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            else:
                trail.clear()
            cv2.imshow("board", cv2.resize(canvas, (board.width // 2, board.height // 2)))
            if display is not None:
                display.show(warp_for_projector(canvas, proj_calib))

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("c"):
                trail.clear()
        return 0
    finally:
        tracker_hand.close()
        camera.release()
        if display is not None:
            display.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    sys.exit(main())
