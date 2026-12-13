# Subsystem: Display

## Responsibility
Show the pages (zoom, rotation), the pointer, and the projected image. The former `rendering` package was
replaced by the Qt interface.

Owner: **Interface** | Code: `common/resize.py`, `common/drawing/blit.py`, `ui/desktop_app/primitives.py`,
`app/qt_bridge.py`

## Interface
- `resize(image, size, method)`, `sample(image, xs, ys, method)`: nearest or bilinear
- `view_page(...)`: visible part of a page after rotation and zoom; `shrink(img, max_w, max_h)`
- `Affine`: mapping between page and view coordinates

## Algorithm
For each view pixel `u`, the source position is `(u + 0.5 - x0) / k - 0.5`. Only the visible part is sampled.
The result is cached; `nearest` is used while drawing or panning. In projection mode the window is grabbed,
pre-warped with the projector calibration by our own inverse-mapping bilinear warp (common/warp.py, tables computed once) and shown full screen on the projector (`render.monitor_index`).

## Pointer
Arrow (menus), ring (drawing), magnifier (zoom tool). Sizes: Off, Small, Medium, Large.

## Predefined functions used
| Function | Why |
|----------|-----|
| `QPainter`, `QImage` | display of pixels, pointer shapes |
| `QWidget.grab` | copy of the interface for the projector |
| `cv2.warpPerspective` | optional fast backend of the projector pre-warp (`WHITEBOARD_WARP=opencv`); the default is our own NumPy warp (`common/warp.py`) |

Zoom, resize and the projector pre-warp are our own NumPy code.

## Limitations
No pre-filtering: strong downscaling looks harsh.

## Testing
`tests/common/test_resize.py`, `tests/common/test_blit_fill.py`.