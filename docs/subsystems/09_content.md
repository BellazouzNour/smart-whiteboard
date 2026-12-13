# Subsystem: Content

## Responsibility
The teaching material: images and courses.

Owner: **Interface** | Code: `ui/desktop_app/sources.py`, `pages/images.py`, `pages/courses.py` |
Used by: `ui`

## Interface
- `Surface`: one page (base picture + `Canvas` annotations, kept when the page changes)
- Sources: paper, image files, PDF

## Content
- A course is a PDF file or a folder of images, imported into `data/courses/`.
- Images are imported into `data/images/`.
- Both folders are git-ignored.
- Courses offer page navigation, "go to page", text search (PDF), zoom, rotation and full-screen presentation.

## Algorithm
Pages are loaded on demand. PDF pages are rendered at `PDF_SCALE`. Images larger than `MAX_SIDE` are reduced
with our resize code. Transparent images are blended on white.

## Predefined functions used
| Function | Why |
|----------|-----|
| `PyMuPDF` | decoding, rendering and searching PDF files |
| `QImageReader` | decoding image files |

## Degenerate cases
| Case | Result |
|------|--------|
| Unreadable image | grey sheet, no crash |
| No image imported | message asking to import one |

## Limitations
The former JSON lesson format was removed.