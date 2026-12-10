"""Run automatic board calibration from a webcam and save data/calibration/board.json."""
from __future__ import annotations

import argparse

import cv2

from whiteboard.calibration import (
    BoardNotFoundError,
    CalibrationSession,
    save_calibration,
)
from whiteboard.camera import CameraConfig, OpenCVCamera
from whiteboard.common.types import BoardSpec


def main() -> None:
    parser=argparse.ArgumentParser(); parser.add_argument("--camera",type=int,default=0); parser.add_argument("--width",type=int,default=1280); parser.add_argument("--height",type=int,default=720); parser.add_argument("--board-width",type=int,default=1280); parser.add_argument("--board-height",type=int,default=720); parser.add_argument("--frames",type=int,default=12); parser.add_argument("--output",default="data/calibration/board.json")
    args=parser.parse_args() 
    # Same capture path as the application and the other demos: a calibration is only valid for
    # the exact image (orientation, size) that they will receive.
    camera = OpenCVCamera(
        CameraConfig(source=args.camera, width=args.width, height=args.height)
    )
    session=CalibrationSession(BoardSpec(args.board_width,args.board_height),args.frames)
    result=None
    try:
        while True:
            captured = camera.read()
            if captured is None:
                raise RuntimeError("Camera frame read failed")
            frame = captured.image
            display=frame.copy()
            try:
                complete=session.update(frame)
                # Re-run detector for drawing only after successful update.
                from whiteboard.calibration import detect_board
                det=detect_board(frame)
                pts=det.corners.astype(int).reshape(-1,1,2)
                cv2.polylines(display,[pts],True,(0,220,0),3)
                for i,(x,y) in enumerate(det.corners.astype(int)): cv2.putText(display,str(i+1),(x,y),cv2.FONT_HERSHEY_SIMPLEX,0.8,(0,0,255),2)
                status=f"Stable frames: {session.progress}/{args.frames}"
                if complete:
                    result=session.compute(); save_calibration(result,args.output)
                    print(f"Calibration saved: {args.output}; error={result.reprojection_error:.3f} board units")
                    break
            except BoardNotFoundError as exc:
                status=f"Board not detected: {exc}"
            cv2.putText(display,status,(20,35),cv2.FONT_HERSHEY_SIMPLEX,0.65,(0,255,255),2)
            cv2.putText(display,"Keep all 4 board corners visible | Q: quit",(20,65),cv2.FONT_HERSHEY_SIMPLEX,0.55,(255,255,255),2)
            cv2.imshow("Automatic board calibration",display)
            if cv2.waitKey(1)&0xFF in (ord('q'),27): break
    finally:
        camera.release(); cv2.destroyAllWindows()
    if result is None: print("Calibration cancelled; no file was written.")
if __name__=="__main__": main()
