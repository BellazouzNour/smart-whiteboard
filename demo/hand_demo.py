"""Show the camera (or a video) with the tracked fingertip. Press 'q' to quit.

Run from the repository root:  python demo/hand_demo.py
Needs the model file assets/models/hand_landmarker.task.
"""
import sys
import time

import cv2

from whiteboard.camera import CameraConfig, OpenCVCamera
from whiteboard.hand_tracking import HandTracker

sys.path.insert(0, "src")

# 0 = first webcam. #link = recorded video
url = "http://192.168.100.7:4747/video"
camera = OpenCVCamera(CameraConfig(source=url))
tracker = HandTracker()
last_time = time.perf_counter()

while True:
    frame = camera.read()
    if frame is None:         # video ended or camera lost
        break

    detection = tracker.track(frame.image, frame.timestamp)

    if detection.found:
        # small green dots for the 21 landmarks
        for x, y in detection.landmarks_px:
            cv2.circle(frame.image, (int(x), int(y)), 3, (0, 255, 0), -1)
        # big red circle on the pointer (the fingertip)
        px, py = detection.pointer_px
        cv2.circle(frame.image, (int(px), int(py)), 10, (0, 0, 255), 2)
        text = f"pointer: ({px:.0f}, {py:.0f})  conf {detection.confidence:.2f}"
    else:
        text = "no hand"

    now = time.perf_counter()
    fps = 1 / (now - last_time)
    last_time = now
    cv2.putText(frame.image, f"{fps:.1f} fps | {text}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
    cv2.imshow("hand demo", frame.image)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

tracker.close()
camera.release()
cv2.destroyAllWindows()
