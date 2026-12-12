import sys
import time

import cv2

from whiteboard.camera import CameraConfig, OpenCVCamera

sys.path.insert(0, "src")     # lets Python find the whiteboard package

# 0 = webcamera  url = phone camera
url = "http://192.168.100.7:4747/video"
camera = OpenCVCamera(CameraConfig(source=url))
last_time = time.perf_counter()

while True:
    frame = camera.read()

    if frame is None:         # video ended or camera lost
        break

    # fps = 1 / (time between two frames)
    now = time.perf_counter()
    fps = 1 / (now - last_time)
    last_time = now

    # write the fps on the image, then show it
    cv2.putText(frame.image, f"{fps:.1f} fps", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
    cv2.imshow("camera demo", frame.image)

    if cv2.waitKey(1) & 0xFF == ord("q"):   # wait 1 ms for a key press
        break

camera.release()
cv2.destroyAllWindows()
