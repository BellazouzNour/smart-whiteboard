"""Lens calibration of the camera (intrinsics K + distortion) with a printed chessboard.

Run from the repository root, ONCE per camera / resolution / zoom:
    python demo/calibrate_camera.py --save-pattern     # writes data/calibration/chessboard_9x6.png, print it
    python demo/calibrate_camera.py                    # then show the printed pattern to the camera

Glue the printed pattern on something FLAT and rigid (cardboard). Then:
    SPACE  take a view (only accepted when the whole pattern is detected, green corners)
    c      compute and save data/calibration/camera.json (needs >= 10 views)
    u      toggle the straightened preview (straight lines must look straight)
    q      quit
Take 12-20 views: pattern near and far, tilted left/right/up/down, in all parts of the image,
especially near the borders. Turn the camera auto-focus OFF if you can (focus changes K).
After this, run demo/calibrate_projector.py again (the board calibration must be redone).
"""
import argparse
import sys

import cv2
import numpy as np

sys.path.insert(0, "src")
from whiteboard.calibration import (
    DEFAULT_INTRINSICS_PATH,
    IntrinsicsError,
    Undistorter,
    calibrate_intrinsics,
    find_chessboard,
    save_intrinsics,
)
from whiteboard.camera import CameraConfig, OpenCVCamera
from whiteboard.projector_calibration import PatternSpec
from whiteboard.projector_calibration.core import make_chessboard_pattern

PATTERN = (PatternSpec().cols, PatternSpec().rows)  # inner corners: 9 x 6


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--camera", default="0")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--out", default=DEFAULT_INTRINSICS_PATH)
    ap.add_argument("--save-pattern", action="store_true", help="write the chessboard image to print, then exit")
    args = ap.parse_args(argv)

    if args.save_pattern:
        image, _ = make_chessboard_pattern((1400, 1000))  # A4-like ratio, white margin included
        cv2.imwrite("data/calibration/chessboard_9x6.png", image)
        print("written: data/calibration/chessboard_9x6.png (print it at 100 %, glue it on a flat board)")
        return 0

    source = int(args.camera) if args.camera.isdigit() else args.camera
    camera = OpenCVCamera(CameraConfig(source=source, width=args.width, height=args.height))
    views, undistorter, show_fixed = [], None, False
    try:
        while True:
            frame = camera.read()
            if frame is None:
                break
            image = frame.image
            size = (image.shape[1], image.shape[0])
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            corners = find_chessboard(gray, PATTERN)
            view = image.copy()
            if show_fixed and undistorter is not None:
                view = undistorter.apply(view)
            elif corners is not None:
                cv2.drawChessboardCorners(view, PATTERN, corners.astype(np.float32).reshape(-1, 1, 2), True)
            msg = f"views: {len(views)} (need 10+)  |  pattern {'FOUND' if corners is not None else 'not found'}"
            cv2.putText(view, msg, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            cv2.imshow("camera calibration", view)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord(" ") and corners is not None:
                views.append(corners)
                print(f"view {len(views)} taken")
            if key == ord("c"):
                try:
                    intr = calibrate_intrinsics(views, PATTERN, size)
                except IntrinsicsError as exc:
                    print(f"REFUSED: {exc}")
                    continue
                save_intrinsics(intr, args.out)
                undistorter = Undistorter(intr)
                print(f"saved {args.out}: RMS {intr.rms_px:.2f} px with {intr.views} views")
                print(f"  fx={intr.camera_matrix[0, 0]:.1f} fy={intr.camera_matrix[1, 1]:.1f} "
                      f"cx={intr.camera_matrix[0, 2]:.1f} cy={intr.camera_matrix[1, 2]:.1f}  k1,k2={intr.dist_coeffs[:2].round(4)}")
                print("press u to check that straight lines look straight")
            if key == ord("u") and undistorter is not None:
                show_fixed = not show_fixed
        return 0
    finally:
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    sys.exit(main())