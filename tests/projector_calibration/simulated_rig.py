"""Simulated camera + projector + board, for tests only.

It renders what a camera would see: a wall, a white board, room light, and the light
of whatever image is "projected". It is a SYNTHETIC check of the software, not a
measurement on real hardware.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

CAM = (1280, 720)

BOARD_QUAD = np.array(
    [[210, 95], [1050, 130], [1080, 640], [190, 610]], dtype=float
)  # TL TR BR BL
PROJ_QUAD = np.array(
    [[120, 40], [1150, 90], [1190, 690], [90, 650]], dtype=float
)  # image of the projector frame


@dataclass
class Frame:
    image: np.ndarray
    timestamp: float
    index: int


def homography_from(src, dst):
    return cv2.getPerspectiveTransform(np.float32(src), np.float32(dst)).astype(float)


class SimulatedRig:
    def __init__(
        self,
        board_quad=BOARD_QUAD,
        proj_quad=PROJ_QUAD,
        proj_size=(1280, 720),
        ambient=0.6,
        gain=0.4,
        board_albedo=0.9,
        wall_albedo=0.5,
        noise=1.0,
        seed=0,
        projector_connected=True,
        drift_after_frames=None,
        drift_px=25.0,
    ):
        self.board_quad = np.asarray(board_quad, float)
        self.proj_size = proj_size
        pw, ph = proj_size
        proj_corners = np.array([[0, 0], [pw - 1, 0], [pw - 1, ph - 1], [0, ph - 1]], float)
        self.H_proj_to_cam = homography_from(proj_corners, proj_quad)
        self.H_proj_to_cam_late = homography_from(
            proj_corners, np.asarray(proj_quad, float) + drift_px
        )
        self.ambient, self.gain, self.noise = ambient, gain, noise
        self.projector_connected = projector_connected
        self.drift_after_frames = drift_after_frames
        self.rng = np.random.default_rng(seed)
        self._shown = np.zeros((ph, pw, 3), np.uint8)
        self._index = 0

        albedo = np.full((CAM[1], CAM[0]), wall_albedo, np.float32)
        pts = np.round(self.board_quad * 16).astype(np.int32)
        cv2.fillConvexPoly(albedo, pts, float(board_albedo), cv2.LINE_AA, 4)
        self.albedo = albedo

    # ProjectorDisplay protocol
    def show(self, image_bgr):
        if self.projector_connected:
            self._shown = image_bgr

    def close(self):
        pass

    # CameraLike protocol
    def read(self):
        H = self.H_proj_to_cam
        if (
            self.drift_after_frames is not None
            and self._index >= self.drift_after_frames
        ):
            H = self.H_proj_to_cam_late
        proj = cv2.cvtColor(self._shown, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        lit = cv2.warpPerspective(proj, H, CAM, flags=cv2.INTER_LINEAR, borderValue=0)
        lit = cv2.GaussianBlur(lit, (0, 0), 1.0)
        img = self.albedo * (self.ambient + self.gain * lit) * 255.0
        img = img + self.rng.normal(0, self.noise, img.shape)
        img = np.clip(img, 0, 255).astype(np.uint8)
        frame = Frame(
            cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), self._index / 30.0, self._index
        )
        self._index += 1
        return frame

    def render_with(self, projector_image):
        """Camera frame seen when `projector_image` is projected (no drift)."""
        self._shown = projector_image
        saved, self.drift_after_frames = self.drift_after_frames, None
        frame = self.read()
        self.drift_after_frames = saved
        return frame.image

    def board_to_cam(self, board_pts, board_size=(1280, 720)):
        w, h = board_size
        H = homography_from(
            np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], float), self.board_quad
        )
        p = (
            np.hstack([np.asarray(board_pts, float), np.ones((len(board_pts), 1))])
            @ H.T
        )
        return p[:, :2] / p[:, 2:3]
