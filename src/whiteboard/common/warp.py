"""Perspective warp written with plain NumPy (no cv2.warpPerspective).

Principle (INVERSE mapping): for every pixel (u, v) of the OUTPUT image we ask "which
point of the SOURCE image lands here?" with the inverse homography, then read the source
there. Going forward (source -> output) would leave holes; going backward never does.

The source positions and bilinear weights depend only on the homography, not on the
picture. They are computed ONCE in ``WarpMap`` and reused for every frame, so a frame
costs only a few array reads.

Pixel convention: coordinates are pixel INDICES (the centre of the top-left pixel is
(0, 0)), the same convention as the homographies of the project and as OpenCV.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from whiteboard.common.types import FloatArray


class WarpMap:
    """Precomputed inverse map: output pixel -> 4 source pixels + bilinear weights.

    H_src_to_dst : 3x3 homography from source pixels to output pixels.
    src_size     : (width, height) of the source images that will be warped.
    out_size     : (width, height) of the output image.
    Output pixels whose source position falls OUTSIDE the source stay black.
    """

    def __init__(
        self,
        H_src_to_dst: FloatArray,
        src_size: tuple[int, int],
        out_size: tuple[int, int],
        method: str = "bilinear",
    ) -> None:
        if method not in ("nearest", "bilinear"):
            raise ValueError(f"method must be 'nearest' or 'bilinear', got {method!r}")
        sw, sh = src_size
        ow, oh = out_size
        self.src_size, self.out_size, self.method = (sw, sh), (ow, oh), method

        Hinv = np.linalg.inv(np.asarray(H_src_to_dst, dtype=np.float64))
        v, u = np.mgrid[0:oh, 0:ow]  # u: column, v: row of each OUTPUT pixel
        # homogeneous product, written out: (x, y, w) = Hinv @ (u, v, 1)
        x = Hinv[0, 0] * u + Hinv[0, 1] * v + Hinv[0, 2]
        y = Hinv[1, 0] * u + Hinv[1, 1] * v + Hinv[1, 2]
        w = Hinv[2, 0] * u + Hinv[2, 1] * v + Hinv[2, 2]
        w = np.where(np.abs(w) < 1e-12, 1e-12, w)
        x, y = x / w, y / w  # perspective division

        eps = 1e-6
        inside = (x >= -eps) & (x <= sw - 1 + eps) & (y >= -eps) & (y <= sh - 1 + eps)
        self._out_idx = np.flatnonzero(inside)  # flat positions of the output pixels we fill
        x = np.clip(x[inside], 0, sw - 1)
        y = np.clip(y[inside], 0, sh - 1)

        if method == "nearest":
            xi = np.floor(x + 0.5).astype(np.intp)
            yi = np.floor(y + 0.5).astype(np.intp)
            self._i00 = yi * sw + xi
        else:
            x0 = np.minimum(np.floor(x).astype(np.intp), sw - 2)
            y0 = np.minimum(np.floor(y).astype(np.intp), sh - 2)
            fx, fy = x - x0, y - y0
            self._i00 = y0 * sw + x0  # flat index of the top-left neighbour
            self._i10 = self._i00 + 1  # right neighbour
            self._i01 = self._i00 + sw  # lower neighbour
            self._i11 = self._i01 + 1  # lower-right neighbour
            # Weights in 1/256 (integers): no float arithmetic in the per-frame loop.
            # The four weights always sum to exactly 256, so a flat colour stays unchanged.
            w00 = np.rint((1 - fx) * (1 - fy) * 256)
            w10 = np.rint(fx * (1 - fy) * 256)
            w01 = np.rint((1 - fx) * fy * 256)
            self._w = (
                w00.astype(np.uint16),
                w10.astype(np.uint16),
                w01.astype(np.uint16),
                (256 - w00 - w10 - w01).astype(np.uint16),
            )

    def _warp_channel(self, channel: NDArray[np.uint8]) -> NDArray[np.uint8]:
        """One colour plane (flat array of the source) -> one flat output plane."""
        out = np.zeros(self.out_size[0] * self.out_size[1], np.uint8)
        if self.method == "nearest":
            out[self._out_idx] = np.take(channel, self._i00)
            return out
        w00, w10, w01, w11 = self._w
        acc = np.take(channel, self._i00).astype(np.uint16) * w00
        acc += np.take(channel, self._i10).astype(np.uint16) * w10
        acc += np.take(channel, self._i01).astype(np.uint16) * w01
        acc += np.take(channel, self._i11).astype(np.uint16) * w11
        out[self._out_idx] = (acc + 128) >> 8  # divide by 256, rounded (max 65408: no overflow)
        return out

    def apply(self, image: NDArray[np.uint8]) -> NDArray[np.uint8]:
        """Warp one (H, W, 3) uint8 image of the source size. Returns (out_h, out_w, 3)."""
        h, w = image.shape[:2]
        if image.ndim != 3 or (w, h) != self.src_size:
            raise ValueError(
                f"expected a {self.src_size[0]}x{self.src_size[1]}x3 image, got {image.shape}"
            )
        # np.take on a contiguous plane is several times faster than image[y, x] indexing.
        planes = [
            self._warp_channel(np.ascontiguousarray(image[:, :, c]).ravel())
            for c in range(image.shape[2])
        ]
        return np.stack(planes, axis=-1).reshape(self.out_size[1], self.out_size[0], -1)


def warp_perspective(
    image: NDArray[np.uint8],
    H_src_to_dst: FloatArray,
    out_size: tuple[int, int],
    method: str = "bilinear",
) -> NDArray[np.uint8]:
    """One-shot warp (builds the map each call). For video, keep a ``WarpMap`` instead."""
    h, w = image.shape[:2]
    return WarpMap(H_src_to_dst, (w, h), out_size, method).apply(image)