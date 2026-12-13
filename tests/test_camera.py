import cv2
import numpy as np
import pytest

from whiteboard.camera import CameraConfig, OpenCVCamera


@pytest.fixture
def video(tmp_path):
    """A 5-frame video made on the fly: no webcam and no recording needed."""
    path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10.0, (64, 48))
    for i in range(5):
        writer.write(np.full((48, 64, 3), 40 * i, np.uint8))
    writer.release()
    return str(path)


def test_video_file_is_read_like_a_webcam(video):
    camera = OpenCVCamera(CameraConfig(source=video))
    frames = []
    while (frame := camera.read()) is not None:
        frames.append(frame)
    camera.release()
    assert len(frames) == 5
    assert frames[0].image.shape == (48, 64, 3) and frames[0].image.dtype == np.uint8
    assert [f.index for f in frames] == [0, 1, 2, 3, 4]
    assert all(b.timestamp >= a.timestamp for a, b in zip(frames, frames[1:]))


def test_mirror_flips_left_right(video):
    plain = OpenCVCamera(CameraConfig(source=video)).read().image
    mirrored = OpenCVCamera(CameraConfig(source=video, mirror=True)).read().image
    assert np.array_equal(mirrored, plain[:, ::-1])


def test_unreadable_source_gives_a_clear_error(tmp_path):
    with pytest.raises(RuntimeError, match="Cannot open video source"):
        OpenCVCamera(CameraConfig(source=str(tmp_path / "missing.avi")))