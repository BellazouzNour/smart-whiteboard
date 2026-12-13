# Subsystem: Drawing

## Responsibility
The drawing canvas (strokes, shapes, eraser, pictures, moving objects, undo / redo / clear) and the drawing
primitives, written with NumPy.

Owner: **Interaction** | Package: `src/whiteboard/drawing/` | Depends on: `common` | Used by: `ui`

## Interface
- `Pen(color_bgr, thickness, alpha=1.0, erase=False)`; `PALETTE`, `SIZES`
- `Canvas(width, height, background)`: 3 values = BGR image, 4 = transparent BGRA layer
  - strokes: `begin_stroke`, `add_point`, `set_points`, `end_stroke`, `cancel`
  - objects: `add_picture(pixels, x, y)`, `begin_move(x, y)`, `move_by(dx, dy)`, `end_move`
  - editing: `clear`, `undo`, `redo`
  - output: `image` (live pixels), `render()` (copy), `version` (changes with the image)
- `primitives`: `draw_line`, `draw_disk`, `smooth_polyline`, `ellipse_points`

## Algorithm
- **Lines:** disks stamped along the segment (vectorised).
- **History:** strokes, pictures and moves are stored; undo removes the last entry and redraws.
- **Marker:** the stroke is drawn in a mask, then blended: `out = src*a + dst*(1-a)`.
- **Pictures:** premultiplied BGRA, `out = src + dst*(1-a)`, clipped to the page.
- **Picking:** distance to the stroke segments, or inside test for closed shapes and pictures.
- **Smoothing:** quadratic Bezier curves through the mid-points.

## Predefined functions used
NumPy array operations only.

## Degenerate cases
| Case | Result |
|------|--------|
| Undo / redo with nothing to do | returns `False` |
| `add_point` without `begin_stroke` | ignored |
| `begin_move` on empty space | returns `False` |
| Object partly outside the page | clipped |

## Limitations
An eraser stroke can cut an object moved under it. Undo redraws the whole history, so it slows down with many
strokes.

## Testing
`tests/test_canvas.py`, `tests/test_drawing_primitives.py`.