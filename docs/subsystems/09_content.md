# Subsystem: Content (Image, Zoom, Lesson, Objects)

## Responsibility

The teaching material shown on the board: image display with zoom, a small lesson made of pages, and draggable
objects. These are the "three other free functionalities" of the project (image and zoom, teaching content,
usability) plus drag and drop.

Owner: **Interface** | Package: `src/whiteboard/content/` | Depends on: `common` | Used by: `app`, `rendering`

## Interface

```python
class ImageViewer:
    def __init__(self, board: BoardSpec, config: ViewerConfig | None = None) -> None: ...   # NEW optional arg
    def load(self, path: str) -> None: ...
    def set_image(self, image: NDArray[np.uint8]) -> None: ...                # NEW: image already in memory
    has_image: bool                                                           # NEW (property)
    zoom: float                                                               # NEW (property), 1.0 = fitted
    scale: float                                                              # NEW (property), board px per image px
    def image_xy_at(self, board_xy: tuple[float, float]) -> tuple[float, float] | None: ...   # NEW
    def zoom_in(self, center: tuple[float, float] | None = None) -> None: ...
    def zoom_out(self, center: tuple[float, float] | None = None) -> None: ...
    def pan(self, dx: float, dy: float) -> None: ...
    def reset_view(self) -> None: ...
    def render(self) -> NDArray[np.uint8]:      # (board.height, board.width, 3)
        ...

@dataclass(frozen=True)
class ViewerConfig:                                                           # NEW
    zoom_step: float = 1.5; max_zoom: float = 8.0
    background: tuple[int, int, int] = (20, 20, 20); method: str = "bilinear"

def resize(image: NDArray[np.uint8], size: tuple[int, int],
           method: str = "bilinear") -> NDArray[np.uint8]:
    """Our own resize ("nearest" | "bilinear"). size = (width, height)."""

@dataclass(frozen=True)
class LessonPage:
    title: str
    kind: str                                   # "text" | "image" | "draw" (ValueError otherwise)
    content: str                                # text, image path (relative to assets/ or absolute), or instruction

class Lesson:
    def __init__(self, pages: list[LessonPage], title: str = "") -> None: ...   # NEW optional title; ValueError if empty
    def next(self) -> LessonPage: ...           # stops on the last page (no wrap-around)
    def previous(self) -> LessonPage: ...       # stops on the first page
    def goto(self, index: int) -> LessonPage: ...    # IndexError if the page does not exist
    def restart(self) -> LessonPage: ...        # NEW
    index: int; count: int; at_start: bool; at_end: bool; pages: list[LessonPage]   # NEW (properties)
    @property
    def current(self) -> LessonPage: ...
    @classmethod
    def from_file(cls, path: str | Path) -> "Lesson": ...      # NEW: JSON, see "Lesson file format"

@dataclass(frozen=True)
class LessonStyle:                                               # NEW: sizes and colors of the pages
    ...

class LessonRenderer:                                            # NEW: draws the current page
    def __init__(self, board: BoardSpec, assets_dir: str | Path | None = None,
                 style: LessonStyle | None = None, viewer_config: ViewerConfig | None = None) -> None: ...
    viewer: ImageViewer                         # the viewer used by image pages (app may zoom / pan it)
    draw_area: Rect                             # drawing area of "draw" pages
    def render(self, lesson: Lesson) -> NDArray[np.uint8]:     # (board.height, board.width, 3), read-only
        ...

def wrap_text(text: str, max_width: int, scale: float, thickness: int = 2) -> list[str]: ...   # NEW

@dataclass
class DraggableObject:
    id: str
    rect: Rect                                  # whiteboard.common.types.Rect
    def contains(self, xy: tuple[float, float]) -> bool: ...
    def move_to(self, xy: tuple[float, float]) -> None: ...

class ObjectLayer:
    def __init__(self, objects: list[DraggableObject]) -> None: ...
    def pick(self, xy: tuple[float, float]) -> DraggableObject | None: ...
    def render(self, frame: NDArray[np.uint8]) -> None: ...
```

Note: `Rect` lives in `whiteboard.common.types` (shared with `ui`), so the two packages stay independent.

> **Status.** Implemented so far: `ImageViewer`, `resize` (image and zoom), and the lesson (`LessonPage`, `Lesson`,
> `LessonRenderer`, a complete French lesson on Pythagoras in `assets/lessons/pythagore.json`).
> `DraggableObject` and `ObjectLayer` (`content/objects.py`) are implemented: pick on a click, follow the pointer, drop on the next click.
> **Interface changes to validate with the team** (marked NEW): `ViewerConfig`, `set_image`, `has_image`, `zoom`,
> `scale`, `image_xy_at`, `Lesson.title / restart / from_file / index / count / at_start / at_end / pages`,
> `LessonStyle`, `LessonRenderer`, `wrap_text`. All additions have defaults or are read-only, so code written
> against the previous interface keeps working.
>
> **How `app` (10) uses it.** The zoom actions emitted by the menu (`zoom:in`, `zoom:out`, `zoom:reset`, see spec 08)
> map to `viewer.zoom_in(pointer)`, `viewer.zoom_out(pointer)` and `viewer.reset_view()`. On the lesson screen the
> presentation remote is the navigation: **left click (Next) calls `lesson.next()`, right click (Previous) calls
> `lesson.previous()`**; the page is drawn with `lesson_renderer.render(lesson)` as a layer of the `Scene`. On a
> `draw` page, the drawing subsystem (06) draws on top of that frame, inside `lesson_renderer.draw_area` (our proposal:
> to agree with the owner of 06). `lesson.restart()` is for the Reset action.

## Requirements

- [x] Load and display an image fitted to the board, zoom in/out around a point, return to the original view
- [x] Zoom without leaving the image bounds; keep image quality acceptable (bilinear resize)
- [x] A short, coherent lesson sequence: menu, text page, image page, drawing/annotation, navigation (needed for the demo)
- [x] Draggable object (pick on click, move with the pointer, drop on next click)
- [x] Sample images and lesson content stored in `assets/`: `assets/lessons/pythagore.json` (9 pages, in French),
      `assets/images/pythagore_*.png` (generated by `scripts/make_lesson_assets.py`, our own figures, no copyright
      issue) and a generic test image `assets/images/sample_diagram.png` (`scripts/make_sample_assets.py`)
- [x] French text with accents on every OpenCV version (see spec 07)

## What each remote click does (proposal for `app` (10))

The remote has two buttons: **Next = left click**, **Previous = right click**, at the pointer position (`dev` keys: `n` and
`p`). `ui` (08) now has toolbars with buttons for everything (zoom, page, pen...), so the clicks on **buttons** are handled
by `ui.handle_click`; a click that returns `[]` is not on a button and can be used on the content:

| Window | Click on a button | Left click on the content | Right click on the content |
|--------|-------------------|---------------------------|----------------------------|
| Images | `zoom:*`, `image:select:*` (08) | zoom in at the pointer: `viewer.zoom_in(point)` | zoom out at the pointer |
| Lesson | `lesson:previous`, `lesson:next`, `zoom:*` (08) | next page: `lesson.next()` | previous page: `lesson.previous()` |
| Draw | `pen:*`, `draw:*` (08) | start / stop drawing (06) | (free) |

The zoom buttons zoom around the board center (the pointer is on the button). To **zoom a lesson page**, the application can
put the rendered page (`lesson_renderer.render(lesson)`, cropped to `ui.content_area`) in an `ImageViewer` of the size of the
content area, as `demo/ui_demo.py` does. Inside an application window the lesson renderer is created with
`LessonStyle(show_chrome=False, footer_h=100, body_top=150)`: the toolbar of `ui` already shows the page number and the
title bar replaces the page's own bar. Open question: panning a zoomed page with two buttons (a drag as pick / move / drop
would reuse the scheme of draggable objects; `viewer.pan(dx, dy)` already exists).

## Dev vs demo

Identical in both modes.

## Algorithm

### Image and zoom (implemented)

**Fit.** The board is `bw x bh` and the image `iw x ih`. The fitted scale is `fit = min(bw / iw, bh / ih)` (the
whole image is visible, ratio kept; the rest of the board is background). The zoom multiplies it:
`scale = fit * zoom` board pixels per image pixel, with `zoom` in `[1, max_zoom]`.

**View state.** The view is the image coordinates `origin = (ox, oy)` of the top-left pixel of the board. A board point
`b` shows the image point `origin + b / scale`. Visible size in image pixels: `bw / scale` by `bh / scale`.

**Zoom around a point.** To zoom around the board point `c`, the image point under it must not move:
`p = origin + c / scale_old`, then `origin_new = p - c / scale_new`. `zoom_in` multiplies the zoom by `zoom_step`
(default 1.5), `zoom_out` divides it; the result is clamped to `[1, max_zoom]`. A center outside the board is clamped
to the board. Without an argument the center is the middle of the board.

**Staying inside the image (`_clamp`).** Along each axis, if the visible size is smaller than the image, the origin is
clamped to `[0, image_size - visible_size]` (never shows outside). Otherwise (the image is smaller than the board
along that axis, as in the fitted view) the image is centered: `origin = (image_size - visible_size) / 2`, which is
negative and produces the bars around the image. At `zoom = 1` the long axis exactly fills the board.

**Pan.** `pan(dx, dy)` drags the image by `(dx, dy)` board pixels: `origin -= (dx, dy) / scale`, then clamped.

**Rendering.** For each board column `u` the source position is `x = ox + (u + 0.5) / scale` (same for rows). Columns
and rows with `0 <= x <= iw` fall on the image; the others stay background. Those are resampled from the original
image with `sample` (below) and pasted into a background-filled frame. The frame is cached until the view changes.

**Resampling (`resize`, `sample`).** Pixel-center convention: output pixel `u` reads the source position
`(u + 0.5) * src_size / out_size - 0.5`; positions are clamped to the image border. `nearest` takes the closest source
pixel (`floor(x + 0.5)`). `bilinear` takes the 4 neighbours: with `x0 = floor(x)`, `fx = x - x0`,
`out = (1 - fy) * ((1 - fx) * p00 + fx * p10) + fy * ((1 - fx) * p01 + fx * p11)`. It is computed in two passes
(horizontal on the needed source rows, then vertical), which is much cheaper than four full gathers. A 1:1 resize
returns exactly the same image. Limit: no pre-filtering, so shrinking an image by more than about 2x looks harsh;
sample images should be close to the board resolution.

### Lesson (implemented)

**Pages and navigation.** A lesson is a non-empty list of pages and a current index. `next()` and `previous()` stop at
the ends (no wrap-around: an extra click on the last page must not jump back to the start by accident). `goto` raises
`IndexError` for a page that does not exist and keeps the current page.

**Lesson file format (JSON, UTF-8).** `{"title": "...", "pages": [{"title": "...", "kind": "text", "content": ...}]}`
where `content` is a string or a list of lines. A malformed file raises `ValueError` that names the page.

**Text pages.** One paragraph per line. `> formula` makes a highlighted formula (consecutive formula lines share one
box), `- item` a bullet, an empty line a vertical gap, anything else a normal paragraph. Paragraphs are wrapped by
`wrap_text`: words are added to the line while `text_size(line + word) <= max_width`, otherwise a new line starts (a
word wider than the line gets its own line). If all blocks together are taller than the page, the text size is
reduced by 0.05 steps, down to a minimum, until it fits.

**Image pages.** The image is shown by the `ImageViewer` (so zoom and pan work on lesson images). A semi-transparent
title bar and the page number are drawn on a **copy** of the viewer's frame (the cached frame is never modified).
Going to another image loads it and resets the zoom; redrawing the same page keeps the zoom.

**Draw pages.** The instructions are on the left, and a squared drawing area (`draw_area`) is outlined on the right.
The drawing itself belongs to subsystem 06 and is drawn on top of this frame.

**Caching.** Text and draw pages are drawn once and cached (key: page, index, count), so redrawing is free.

### Draggable objects

`ObjectLayer.click(xy)` picks the topmost object under the point, or drops the held one (returns False if the click hit nothing, so `app` can use it otherwise). `ObjectLayer.follow(xy)` is called every frame with the pointer and moves the held object (the object does not jump: the offset at the pick is kept; `bounds` keeps it inside the content area). `drop()` lets go, `reset()` restores the first positions, `render(frame)` draws the objects (the held one with a shadow and a thick outline). **Shapes and text (like Paint).** An object has a `kind`: `block` (labelled box), `text`, or a real shape from `content/shapes.py` (`rect`, `ellipse`, `triangle`, `line`, `arrow`; NumPy only, anti-aliased, optional fill). `ObjectLayer.add / remove / delete_selected / clear / new_id` let the application create and remove objects; `selected` is the last picked or created one; picking uses the real shape (ellipse, triangle, distance to a line). A text box (`set_text`) grows with its text; `layer.editing` shows a cursor. In `demo/ui_demo.py` (Draw window, tools of `ui` 08 above the canvas): **pen** = left click starts / stops freehand drawing; **a shape** = left click sets the first corner, the pointer shows the shape, the next left click validates it, right click cancels; **text** = left click places a box, the keyboard types, Enter validates; **Fill** switches filled / outline; a **right click** picks / drops an object and any click drops the held one; **Delete** removes the selected object; **Undo** removes the last stroke or object; **Clear** / **Reset** remove everything.

## Predefined functions used (justification)

| Function | Why we use it | Reimplemented ourselves? |
|----------|---------------|--------------------------|
| `cv2.imread` | Decoding PNG/JPEG files is outside the scope of the project | No (file decoding only) |
| `common.drawing.draw_text`, `text_size` | Titles, text, labels, the "No image loaded" message (wrap `cv2.putText`, with our own French accents fallback, see spec 07) | No |
| `json` (Python standard library) | Reading the lesson file | No |
| Resize (nearest, bilinear), zoom, pan, clamping, fitting | Core of the subsystem | **Yes** (NumPy only, no `cv2.resize`) |
| Page layout, word wrapping, formula boxes, rounded boxes, gradient background | Lesson pages | **Yes** (plain Python and NumPy, see also spec 07) |

## Configuration

`ViewerConfig` defaults (the YAML file has no `content` section yet; add one if we want to tune these without code).

| Parameter | Default | Description |
|-----------|---------|-------------|
| `zoom_step` | 1.5 | Factor applied by each `zoom_in` (and divided by each `zoom_out`); must be > 1 |
| `max_zoom` | 8.0 | Highest zoom, relative to the fitted view; must be >= 1 |
| `background` | `(20, 20, 20)` | BGR color around the image and when nothing is loaded |
| `method` | `bilinear` | `bilinear` (smooth) or `nearest` (blocky, faster) |

`LessonStyle` defaults (BGR colors; same dark blue palette as the menu).

| Parameter | Default | Description |
|-----------|---------|-------------|
| `margin` | 90 | Left and right margin of the pages, in board pixels |
| `title_scale` | 1.7 | Size of the page title |
| `body_scale`, `min_body_scale` | 1.2, 0.7 | Starting text size, and the smallest size when the text is too long |
| `formula_scale_factor` | 1.25 | Formulas are this much bigger than the body text |
| `line_spacing` | 1.55 | Line height relative to the text height |
| `body_top`, `footer_h` | 190, 70 | Space reserved above the text and for the footer |
| `show_hint` | `False` | Optional footer hint about the remote buttons (off: the toolbar of `ui` replaces it) |
| `show_chrome` | `True` | Page number and title bar of image pages; `False` inside an application window |
| `color_*`, `bg_top`, `bg_bottom` | dark blue palette | Colors of the pages |

## Degenerate cases (what actually happens)

| Case | Result |
|------|--------|
| `load()` of a missing file or of a file that is not an image | `FileNotFoundError`; the previously loaded image stays |
| `set_image()` with a grayscale, float or empty array | `ValueError` |
| `resize()` with a width or height below 1, an unknown method, or a bad image | `ValueError` |
| Zoom, pan or reset with no image loaded | Nothing happens; `render()` shows the background and "No image loaded" |
| Zoom out at the fitted view / zoom in at `max_zoom` | No change |
| Zoom center outside the board | Clamped to the board |
| Pan beyond the image, or any pan at the fitted view along the long axis | Clamped (the view never leaves the image) |
| Tiny (1x1) or extreme-ratio (1x5000) image | Fitted and zoomable, no crash |
| Loading a new image | The view is reset |
| Invalid `ViewerConfig` (`zoom_step <= 1`, `max_zoom < 1`, unknown method) | `ValueError` |
| Image with an alpha channel | Alpha is dropped (`cv2.IMREAD_COLOR`) |
| `Lesson([])`, unknown page kind, image page without a path | `ValueError` |
| `Lesson.goto` with a page that does not exist | `IndexError`, the current page is kept |
| `next()` on the last page / `previous()` on the first | Stays on the same page |
| Lesson file missing / not JSON / wrong structure / bad page | `FileNotFoundError` / `ValueError` (names the page) |
| Image page whose file is missing | A page with the message "Image introuvable : ..." (no crash) |
| Text too long for the page | The text shrinks down to `min_body_scale`; below that it goes past the footer (drawing is clipped) |
| Very small board | Pages and `draw_area` stay inside the board |

## Performance targets

Measured on a 1600x1000 image on a 1280x720 board (development machine): **about 50 ms** to render the fitted view,
**about 38 ms** after a zoom or a pan step, and **0 ms** when the view has not changed (cached frame). It only costs
something when the view changes (a click or a drag step), which is well inside the 100 ms latency target in
`ARCHITECTURE.md`. If dragging feels slow on the demo computer: use `method="nearest"` while dragging, or fixed-point
integer weights in `sample` (about 2x faster, not needed so far). Re-measure on the demo computer.

Lesson pages (development machine): a text page takes **3 to 30 ms** the first time it is shown and **0 ms** afterwards
(cache). An image page takes **about 90 to 120 ms** the first time (PNG decoding and resampling of a 1600x900 image),
which is a short one-off pause when the page changes; zoom and pan then cost 40 to 50 ms as above. If the pause is
a problem on the demo computer: use smaller images (1280x720 is enough) or `method="nearest"`.

## Testing

Tests live in `tests/content/` and run with `pytest`. No hardware needed. A quick mutation check was done: breaking
the zoom-around-a-point formula, the clamping, the navigation limits, the word wrapping or the "draw on a copy" rule
makes tests fail.

| Function | Planned tests | Status |
|----------|---------------|--------|
| `resize`, `sample` (`tests/content/test_resize.py`) | output size, 1:1 identity (both methods), constant image, nearest duplicates and creates no new colors, bilinear weights (0, 1/4, 3/4, 1), value range, 1-pixel image, thin targets, clamped positions, invalid sizes / images / method | done |
| `ImageViewer` fit (`tests/content/test_viewer.py`) | wide and tall images letterboxed, same ratio fills the board, tiny and extreme images, no image | done |
| Zoom | step, point under the center stays fixed, default center, `max_zoom` and minimum, zoom out at fit, center outside the board, never shows outside the image, shows the correct part | done |
| Pan, reset | content follows the pointer, clamped, no effect at fit, reset restores the original view | done |
| Cache, methods, loading, config | cached frame until the view changes, nearest keeps hard edges, bilinear blends, load a PNG, missing / fake file, failed load keeps the image, bad arrays, new image resets the view, config validation | done |
| `Lesson`, `LessonPage` (`tests/content/test_lesson.py`) | valid and invalid kinds, navigation and its limits, `goto`, `restart`, one-page lesson, copies, `from_file` (valid, list of lines, accents, missing, not JSON, 8 malformed structures, error names the page) | done |
| The real lesson (same file) | coherent structure (text, image and draw pages), every image exists, **every page renders and no two pages look identical**, the numbers of the examples are right | done |
| `LessonRenderer`, `wrap_text` (`tests/content/test_lesson_renderer.py`) | wrapped lines fit the width and lose nothing, paragraphs, long word, text pages cached, formulas share one box, bullets, long text shrinks, empty page, small board, draw area, image page (title bar, absolute path, missing image, zoom kept / reset), title bar drawn on a copy | done |
| `DraggableObject`, `ObjectLayer` (`tests/content/test_objects.py`) | contains / move_to, invalid size, unique ids, topmost pick, pick-follow-drop, no jump, click on nothing, drop on another object, bounds, reset, render | done |
| Shapes and text (`tests/content/test_shapes.py`) | every shape draws near its box, unknown shape, clipping, outline vs filled, round ellipse, triangle apex, line direction, arrow head, anti-aliasing, pick on the real shape, text box growth, add / remove / delete selected, reset, render | done |

Runnable demos: `demo/content_demo.py` (image and zoom: `+`/`-` zoom at the pointer, `a d w s` pan, `r` reset, `m` method)
and `demo/lesson_demo.py` (the lesson: `n` next, `p` previous; `--contact-sheet out.png` saves all pages in one picture).
Images are generated by `scripts/make_sample_assets.py` and `scripts/make_lesson_assets.py`.


## Library of lessons and import (`content/library.py`)

A lesson is either a **JSON file** (see "Lesson file format") or a **folder of images**: each image is a page, in natural order
(`slide2` before `slide10`), titled from the file name. A teacher gets such a folder by exporting a presentation as pictures.

| Function | What it does |
|----------|--------------|
| `scan_lessons(folders)` | lists the valid lessons of the folders (`assets/lessons/` built in, `lessons/` imported); broken files are skipped and logged |
| `lesson_from_folder(folder)` / `load_lesson(info)` | builds / opens a lesson (`FileNotFoundError`, `ValueError` if the folder has no image) |
| `import_folder(source, lessons_dir)` | copies only the images into the lessons folder; adds a number if the name exists (`Fractions (2)`); removes a half-copied lesson if the copy fails |
| `choose_folder_dialog()` | system folder picker (tkinter); returns None if cancelled or unavailable. It is used with the mouse of the computer, before the lesson |

Image paths of a JSON lesson are looked up next to the lesson file first (`Lesson.base_dir`), then in `assets/`. Not supported: PDF
(it would need an extra library). Imported lessons are personal data: add `lessons/` to `.gitignore`.
Tests: `tests/content/test_library.py` (natural order, titles, scan, import, name clashes, failed copy, relative paths, picker unavailable).
