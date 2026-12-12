from __future__ import annotations
from .common import *
from .primitives import view_bgra

# ============================================================================= 1. surfaces
def natural_key(p: Path) -> list:
    """Sort 'page2' before 'page10'."""
    return [int(s) if s.isdigit() else s.lower() for s in re.split(r"(\d+)", p.name)]


def list_images(folder: Path) -> list[Path]:
    return sorted((p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXT), key=natural_key)


def unique_path(folder: Path, name: str) -> Path:
    dest = folder / name
    n = 2
    while dest.exists():
        dest = folder / f"{Path(name).stem} ({n}){Path(name).suffix}"
        n += 1
    return dest


class Surface:
    """One annotatable page: a base picture, a transparent ink layer and an undo history.

    The base is loaded on demand (``loader``) and can be released to save memory; the ink
    (what the user drew) is kept, so annotations survive page changes.
    """

    def __init__(self, loader) -> None:
        self._loader = loader
        self._base: QImage | None = None
        self.ink: QImage | None = None  # None = nothing drawn yet
        self.undo_stack: list[QImage | None] = []
        self.redo_stack: list[QImage | None] = []

    @property
    def base(self) -> QImage:
        if self._base is None:
            self._base = self._loader()
        return self._base

    def release(self) -> None:
        self._base = None

    def size(self) -> QSize:
        return self.base.size()

    def ensure_ink(self) -> QImage:
        if self.ink is None:
            self.ink = QImage(self.base.size(), QImage.Format.Format_ARGB32_Premultiplied)
            self.ink.fill(Qt.GlobalColor.transparent)
        return self.ink

    def _snapshot(self) -> QImage | None:
        return None if self.ink is None else self.ink.copy()

    def push_undo(self) -> None:
        """Call before every change of the ink."""
        self.undo_stack.append(self._snapshot())
        del self.undo_stack[:-MAX_UNDO]
        self.redo_stack.clear()

    def undo(self) -> bool:
        if not self.undo_stack:
            return False
        self.redo_stack.append(self._snapshot())
        self.ink = self.undo_stack.pop()
        return True

    def redo(self) -> bool:
        if not self.redo_stack:
            return False
        self.undo_stack.append(self._snapshot())
        self.ink = self.redo_stack.pop()
        return True

    def clear(self) -> bool:
        if self.ink is None:
            return False
        self.push_undo()
        self.ink = None
        return True


class Source:
    """A list of pages (surfaces): blank paper, one image, a folder of images or a PDF."""

    cache = 6  # pages whose picture stays in memory

    def __init__(self, title: str) -> None:
        self.title = title
        self.count = 0
        self._surfaces: dict[int, Surface] = {}
        self._recent: list[int] = []

    def _render(self, index: int) -> QImage:
        raise NotImplementedError

    def surface(self, index: int) -> Surface:
        s = self._surfaces.get(index)
        if s is None:
            s = self._surfaces[index] = Surface(partial(self._render, index))
        if index in self._recent:
            self._recent.remove(index)
        self._recent.append(index)
        while len(self._recent) > self.cache:  # free the oldest pictures, keep their ink
            self._surfaces[self._recent.pop(0)].release()
        return s

    def search(self, term: str) -> list[tuple[int, QRectF]]:
        return []

    def has_text(self) -> bool:
        return False


class PaperSource(Source):
    """The blank, squared sheet of the Draw page."""

    def __init__(self) -> None:
        super().__init__("Drawing")
        self.count = 1

    def _render(self, index: int) -> QImage:
        w, h = PAPER_SIZE
        px = np.full((h, w, 4), 255, np.uint8)  # B, G, R, A: white sheet
        grid = (0xF5, 0xEB, 0xE4)  # #E4EBF5 in B, G, R order
        px[:, ::40, :3] = grid  # a vertical line every 40 pixels (pixel access, no drawLine)
        px[::40, :, :3] = grid  # a horizontal line every 40 pixels
        return QImage(px.data, w, h, 4 * w, QImage.Format.Format_RGB32).copy()


class ImageFileSource(Source):
    """One image, or a folder of images read in natural order."""

    def __init__(self, paths: list[Path], title: str) -> None:
        super().__init__(title)
        self.paths = paths
        self.count = len(paths)

    def _render(self, index: int) -> QImage:
        reader = QImageReader(str(self.paths[index]))
        reader.setAutoTransform(True)  # honours the camera orientation
        size = reader.size()
        if size.isValid() and max(size.width(), size.height()) > MAX_SIDE:
            reader.setScaledSize(size.scaled(MAX_SIDE, MAX_SIDE, Qt.AspectRatioMode.KeepAspectRatio))
        img = reader.read()
        if img.isNull():  # unreadable file: show a grey sheet instead of crashing
            img = QImage(1200, 800, QImage.Format.Format_RGB32)
            img.fill(QColor("#DDE3EC"))
            return img
        # transparent PNGs sit on white: out = colour.alpha + 255.(1 - alpha), computed per pixel
        img = img.convertToFormat(QImage.Format.Format_ARGB32)  # straight (non premultiplied) alpha
        px = view_bgra(img).astype(np.float32)
        a = px[..., 3:4] / 255.0
        out_px = np.empty(px.shape, np.uint8)
        out_px[..., :3] = np.clip(px[..., :3] * a + 255.0 * (1.0 - a) + 0.5, 0, 255).astype(np.uint8)
        out_px[..., 3] = 255
        return QImage(out_px.data, out_px.shape[1], out_px.shape[0], 4 * out_px.shape[1],
                      QImage.Format.Format_RGB32).copy()


class PdfSource(Source):
    """A PDF read with PyMuPDF: page rendering and text search."""

    def __init__(self, path: Path) -> None:
        super().__init__(path.stem)
        if fitz is None:
            raise RuntimeError("PyMuPDF is not installed.\nRun:  pip install pymupdf")
        self.doc = fitz.open(str(path))
        if self.doc.needs_pass:
            raise ValueError("This PDF is protected by a password.")
        self.count = self.doc.page_count
        if self.count == 0:
            raise ValueError("This PDF has no page.")

    def _render(self, index: int) -> QImage:
        pix = self.doc[index].get_pixmap(matrix=fitz.Matrix(PDF_SCALE, PDF_SCALE), alpha=False)
        return QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()

    def search(self, term: str) -> list[tuple[int, QRectF]]:
        """Every place where ``term`` appears: (page index, rectangle in picture pixels)."""
        found = []
        for i in range(self.count):
            page = self.doc[i]
            for r in page.search_for(term):  # not case sensitive
                r = r * page.rotation_matrix  # to the orientation shown on screen
                r.normalize()
                found.append((i, QRectF(r.x0 * PDF_SCALE, r.y0 * PDF_SCALE, r.width * PDF_SCALE, r.height * PDF_SCALE)))
        return found

    def has_text(self) -> bool:
        """False for a scanned PDF (pictures only): nothing can be searched in it."""
        return any(self.doc[i].get_text().strip() for i in range(min(self.count, 30)))


