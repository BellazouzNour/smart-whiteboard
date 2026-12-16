from __future__ import annotations

from ..common import *
from ..drawing import AnnotView
from ..sources import (
    ImageFileSource,
    PdfSource,
    Source,
    list_images,
    natural_key,
    unique_path,
)
from ..widgets import InkBar, font, label, mk, shadow, zoom_buttons


# ----------------------------------------------------------------------------- courses
def course_icon(is_dir: bool) -> QIcon:
    """A yellow folder, or a sheet with a red PDF band."""
    pm = QPixmap(72, 72)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    if is_dir:
        p.setBrush(QColor("#E0A526"))
        p.drawRoundedRect(QRectF(6, 12, 28, 14), 4, 4)
        p.drawRoundedRect(QRectF(6, 18, 60, 44), 5, 5)
        p.setBrush(QColor("#FFCF4D"))
        p.drawRoundedRect(QRectF(6, 26, 60, 36), 5, 5)
    else:
        p.setPen(QPen(QColor("#9AA8BD"), 2))
        p.setBrush(QColor("white"))
        p.drawRoundedRect(QRectF(15, 4, 42, 64), 4, 4)
        p.fillRect(QRectF(8, 36, 44, 20), QColor("#E53935"))
        p.setFont(font(13, True))
        p.setPen(QColor("white"))
        p.drawText(QRectF(8, 36, 44, 20), Qt.AlignmentFlag.AlignCenter, "PDF")
    p.end()
    return QIcon(pm)


class FileList(QListWidget):
    """Left click opens a course (a remote cannot double click)."""

    opened = pyqtSignal(object)  # Path

    def mouseReleaseEvent(self, e) -> None:
        super().mouseReleaseEvent(e)
        item = self.itemAt(e.position().toPoint())
        if item is not None and e.button() == Qt.MouseButton.LeftButton:
            self.opened.emit(Path(item.data(Qt.ItemDataRole.UserRole)))


class LibraryView(QWidget):
    """The courses already imported, shown as icons and file names."""

    openRequested = pyqtSignal(object)  # Path
    deleteRequested = pyqtSignal(object)  # Path

    def __init__(self) -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 30, 40, 24)
        lay.setSpacing(14)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label("Courses", "h1"))
        titles.addWidget(label("Left click: open    Right click: open or delete", "muted"))
        head.addLayout(titles, 1)
        self.import_pdf = mk("Import PDF", "import", "primary")
        self.import_dir = mk("Import folder of images", "folder")
        head.addWidget(self.import_dir)
        head.addWidget(self.import_pdf)
        lay.addLayout(head)
        self.empty = label("No course yet.\nImport a PDF or a folder of images to start.", "muted")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setStyleSheet("font-size: 20px;")
        lay.addWidget(self.empty, 1)
        self.files = FileList()
        self.files.setViewMode(QListWidget.ViewMode.IconMode)
        self.files.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.files.setMovement(QListWidget.Movement.Static)
        self.files.setIconSize(QSize(72, 72))
        self.files.setGridSize(QSize(160, 140))
        self.files.setWordWrap(True)
        self.files.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.files.customContextMenuRequested.connect(self._menu)
        self.files.opened.connect(self.openRequested.emit)
        lay.addWidget(self.files, 1)
        self.refresh()

    def refresh(self) -> None:
        self.files.clear()
        COURSES_DIR.mkdir(exist_ok=True)
        for path in sorted(COURSES_DIR.iterdir(), key=natural_key):
            if path.is_dir() or path.suffix.lower() == ".pdf":
                item = QListWidgetItem(course_icon(path.is_dir()), path.name)
                item.setData(Qt.ItemDataRole.UserRole, str(path))
                item.setToolTip(path.name)
                item.setSizeHint(QSize(150, 130))
                item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
                self.files.addItem(item)
        self.empty.setVisible(not self.files.count())
        self.files.setVisible(bool(self.files.count()))

    def _menu(self, pos) -> None:
        item = self.files.itemAt(pos)
        if item is None:
            return
        self.files.setCurrentItem(item)
        path = Path(item.data(Qt.ItemDataRole.UserRole))
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { font-size: 18px; } QMenu::item { padding: 12px 36px; }")
        open_it = menu.addAction("Open")
        delete = menu.addAction("Delete")
        picked = menu.exec(self.files.viewport().mapToGlobal(pos))
        if picked == open_it:
            self.openRequested.emit(path)
        elif picked == delete:
            self.deleteRequested.emit(path)


class PageGrid(QFrame):
    """'Go to page' panel: a number box and one big button per page."""

    picked = pyqtSignal(int)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("sheet")
        shadow(self)
        self.hide()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 18)
        lay.setSpacing(12)
        head = QHBoxLayout()
        head.addWidget(label("Go to page", "h2"), 1)
        self.spin = QSpinBox()
        self.spin.setMinimumWidth(110)
        go = mk("Go", "next", "primary")
        go.clicked.connect(lambda: self._pick(self.spin.value() - 1))
        close = mk("", "close", "icon", tip="Close")
        close.setMinimumHeight(44)
        close.clicked.connect(self.hide)
        for w in (self.spin, go, close):
            head.addWidget(w)
        lay.addLayout(head)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.body = QWidget()
        self.grid = QGridLayout(self.body)
        self.grid.setSpacing(8)
        self.area.setWidget(self.body)
        lay.addWidget(self.area, 1)

    def open_for(self, count: int, current: int) -> None:
        while self.grid.count():
            self.grid.takeAt(0).widget().deleteLater()
        for i in range(count):
            b = mk(str(i + 1), role="primary" if i == current else "tool")
            b.setFixedSize(66, 46)
            b.clicked.connect(partial(self._pick, i))
            self.grid.addWidget(b, i // 8, i % 8)
        self.spin.setRange(1, count)
        self.spin.setValue(current + 1)
        self.reposition()
        self.show()
        self.raise_()

    def _pick(self, index: int) -> None:
        self.hide()
        self.picked.emit(index)

    def reposition(self) -> None:
        p = self.parentWidget()
        w, h = min(720, p.width() - 60), min(520, p.height() - 60)
        self.setGeometry((p.width() - w) // 2, (p.height() - h) // 2, w, h)


class CourseViewer(QWidget):
    """One open course: pages, search, zoom, rotation, annotations and presentation."""

    closed = pyqtSignal()
    presentRequested = pyqtSignal()
    exitRequested = pyqtSignal()  # the Exit button of the full-screen presentation

    def __init__(self) -> None:
        super().__init__()
        self.source: Source | None = None
        self.index = 0
        self.hits: list[tuple[int, QRectF]] = []
        self.hit_i = -1
        self.view = AnnotView()
        self.view.wheel_pages = True
        self.view.stepRequested.connect(self.step)
        self.view.zoomChanged.connect(self._on_zoom)
        self.view.setToolTip("Click beside the page: left = next page, right = previous page")
        self.tools = InkBar(self.view)

        # --- top bar: back, title, page controls, zoom, find, present
        self.bar = QFrame()
        self.bar.setObjectName("panel")
        bar = QHBoxLayout(self.bar)
        bar.setContentsMargins(12, 8, 12, 8)
        bar.setSpacing(8)
        back = mk("Courses", "back")
        back.clicked.connect(self.closed.emit)
        self.title = label("", "h2")
        self.title.setMinimumWidth(60)
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.prev = mk("", "back", "icon", tip="Previous page (Left)")
        self.prev.setMinimumSize(48, 44)
        self.prev.clicked.connect(lambda: self.step(-1))
        self.page_btn = mk("1 / 1", "grid", tip="Go to a page")
        self.page_btn.setMinimumHeight(44)
        self.page_btn.clicked.connect(self.open_grid)
        self.next = mk("", "next", "icon", tip="Next page (Right)")
        self.next.setMinimumSize(48, 44)
        self.next.clicked.connect(lambda: self.step(1))
        self.find_btn = mk("", "search", "icon", True, tip="Find in the course (Ctrl+F)")
        self.find_btn.setMinimumSize(48, 44)
        self.find_btn.clicked.connect(self.toggle_find)
        self.present_btn = mk("Present", "play", "primary", tip="Full screen: left click = next, right click = previous (F5)")
        self.present_btn.setMinimumHeight(44)
        self.present_btn.clicked.connect(self.presentRequested.emit)
        for w in (back, self.title, self.prev, self.page_btn, self.next):
            bar.addWidget(w) if w is not self.title else bar.addWidget(w, 1)
        bar.addSpacing(8)
        bar.addWidget(self.tools)
        bar.addSpacing(8)
        for b in zoom_buttons(self.view):
            bar.addWidget(b)
        bar.addSpacing(8)
        bar.addWidget(self.find_btn)
        bar.addWidget(self.present_btn)

        # --- find bar (hidden until needed)
        self.find_bar = QFrame()
        self.find_bar.setObjectName("panel")
        fb = QHBoxLayout(self.find_bar)
        fb.setContentsMargins(12, 8, 12, 8)
        fb.setSpacing(8)
        self.find_edit = KbEdit("abc")
        self.find_edit.setPlaceholderText("Find a word in this course")
        self.find_edit.setMinimumHeight(44)
        self.find_edit.textChanged.connect(lambda: self._search_timer.start(300))
        self.find_edit.returnPressed.connect(self._enter)
        self.hit_prev = mk("", "back", "icon", tip="Previous result")
        self.hit_next = mk("", "next", "icon", tip="Next result")
        for b in (self.hit_prev, self.hit_next):
            b.setMinimumSize(48, 44)
        self.hit_prev.clicked.connect(lambda: self.move_hit(-1))
        self.hit_next.clicked.connect(lambda: self.move_hit(1))
        self.count = label("", "muted")
        self.count.setMinimumWidth(130)
        fb.addWidget(self.find_edit, 1)
        fb.addWidget(self.hit_prev)
        fb.addWidget(self.hit_next)
        fb.addWidget(self.count)
        self.find_bar.hide()
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self.run_search)

        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(self.bar)
        right.addWidget(self.find_bar)
        right.addWidget(self.view, 1)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(16)
        lay.addLayout(right, 1)
        self.grid = PageGrid(self)
        self.grid.picked.connect(self.go)
        # Exit button, floating over the slide: only visible in full screen
        self.exit_btn = mk("Exit", "close", "primary", tip="Leave the full screen (Esc)")
        self.exit_btn.setParent(self)
        self.exit_btn.setMinimumSize(120, 48)
        self.exit_btn.clicked.connect(self.exitRequested.emit)
        self.exit_btn.hide()

    # ------------------------------------------------------------------ pages
    def open_source(self, source: Source) -> None:
        self.source = source
        self.title.setText(source.title)
        self.find_edit.clear()
        self.hits, self.hit_i = [], -1
        self.count.setText("")
        self.find_bar.hide()
        self.find_btn.setChecked(False)
        self.go(0)

    def go(self, index: int) -> None:
        if self.source is None:
            return
        self.index = min(max(index, 0), self.source.count - 1)
        self.view.set_surface(self.source.surface(self.index))
        self._show_hits()
        text = f"{self.index + 1} / {self.source.count}"
        self.page_btn.setText(text)
        self.view.badge = text
        self.prev.setEnabled(self.index > 0)
        self.next.setEnabled(self.index < self.source.count - 1)

    def step(self, d: int) -> None:
        if self.source is not None:
            self.go(self.index + d)

    def open_grid(self) -> None:
        if self.source is not None:
            self.grid.open_for(self.source.count, self.index)

    def _on_zoom(self, z: float) -> None:
        self.view.badge = f"{self.index + 1} / {self.source.count}" if self.source else ""

    # ------------------------------------------------------------------ find
    def toggle_find(self) -> None:
        on = self.find_btn.isChecked()
        self.find_bar.setVisible(on)
        if on:
            self.find_edit.selectAll()
            self.window().keyboard.open(self.find_edit, "abc")
        else:
            self.window().keyboard.hide()

    def show_find(self) -> None:
        self.find_btn.setChecked(True)
        self.toggle_find()

    def _enter(self) -> None:
        if self._search_timer.isActive():
            self._search_timer.stop()
            self.run_search()
        else:
            self.move_hit(1)

    def run_search(self) -> None:
        term = self.find_edit.text().strip()
        self.hits = self.source.search(term) if (self.source and term) else []
        self.hit_i = -1
        if not term:
            self.count.setText("")
            self._show_hits()
        elif not self.hits:
            self.count.setText("No result" if self.source.has_text() else "No text in this PDF")
            self._show_hits()
        else:
            self._goto_hit(next((i for i, (pg, _) in enumerate(self.hits) if pg >= self.index), 0))

    def move_hit(self, d: int) -> None:
        if self.hits:
            self._goto_hit(self.hit_i + d)

    def _goto_hit(self, k: int) -> None:
        self.hit_i = k % len(self.hits)
        page, rect = self.hits[self.hit_i]
        if page != self.index:
            self.go(page)
        self._show_hits()
        self.view.focus_rect(rect)
        self.count.setText(f"{self.hit_i + 1} of {len(self.hits)}")

    def _show_hits(self) -> None:
        self.view.hits = [(r, i == self.hit_i) for i, (pg, r) in enumerate(self.hits) if pg == self.index]
        self.view.update()

    # ------------------------------------------------------------------ presentation
    def set_presenting(self, on: bool) -> None:
        self.bar.setVisible(not on)
        self.find_bar.setVisible(not on and self.find_btn.isChecked())
        self.grid.hide()
        self.layout().setContentsMargins(*(0, 0, 0, 0) if on else (18, 16, 18, 16))
        self.view.presenting = on
        self.view.surround = QColor("#0B1220") if on else QColor(theme.cur().surround)
        self.view.fit()
        self.exit_btn.setVisible(on)
        self._place_exit()
        if on:
            self.view.toast("Left click: next    Right click: previous    Exit button: top right", 3200)

    def _place_exit(self) -> None:
        w = max(self.exit_btn.sizeHint().width(), 120)
        self.exit_btn.setGeometry(self.width() - w - 20, 16, w, 48)
        self.exit_btn.raise_()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self.grid.reposition()
        self._place_exit()


class CoursesPage(QStackedWidget):
    """Library (list + import) and the viewer of the course that is open."""

    def __init__(self, main: MainWindow) -> None:
        super().__init__()
        self.main = main
        self.library = LibraryView()
        self.viewer = CourseViewer()
        self.addWidget(self.library)
        self.addWidget(self.viewer)
        self.sources: dict[Path, Source] = {}  # kept open, so annotations survive
        self.library.openRequested.connect(self.open_course)
        self.library.import_pdf.clicked.connect(self.import_pdf)
        self.library.import_dir.clicked.connect(self.import_folder)
        self.viewer.closed.connect(self.show_library)
        self.library.deleteRequested.connect(self.delete_course)

    def delete_course(self, path: Path) -> None:
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        if QMessageBox.question(self, "Delete course", f"Delete '{path.name}' from the list?",
                                yes | no, no) != yes:
            return
        src = self.sources.pop(path, None)
        if isinstance(src, PdfSource):
            src.doc.close()  # Windows cannot delete an open file
        self.viewer.source = None
        try:
            shutil.rmtree(path) if path.is_dir() else path.unlink()
        except OSError as error:
            QMessageBox.warning(self, "Cannot delete", str(error))
        self.library.refresh()

    def show_library(self) -> None:
        self.main.keyboard.hide()
        self.setCurrentWidget(self.library)

    @property
    def in_viewer(self) -> bool:
        return self.currentWidget() is self.viewer

    def open_course(self, path: Path) -> None:
        try:
            src = self.sources.get(path)
            if src is None:
                if path.is_dir():
                    src = ImageFileSource(list_images(path), path.name)
                else:
                    src = PdfSource(path)
                self.sources[path] = src
        except Exception as error:
            QMessageBox.warning(self, "Cannot open this course", str(error))
            return
        self.viewer.open_source(src)
        self.setCurrentWidget(self.viewer)

    def import_pdf(self) -> None:
        if fitz is None:
            QMessageBox.warning(self, "PDF support missing", "Install PyMuPDF first:\n\n    pip install pymupdf")
            return
        files, _ = QFileDialog.getOpenFileNames(self, "Import PDF", "", "PDF files (*.pdf)")
        first = None
        COURSES_DIR.mkdir(exist_ok=True)
        for f in files:
            try:
                PdfSource(Path(f))  # opens it once to check that it is readable
            except Exception as error:
                QMessageBox.warning(self, "Cannot import " + Path(f).name, str(error))
                continue
            dest = unique_path(COURSES_DIR, Path(f).name)
            shutil.copy2(f, dest)
            first = first or dest
        self.library.refresh()
        if first:
            self.open_course(first)

    def import_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Import a folder of images")
        if not folder:
            return
        images = list_images(Path(folder))
        if not images:
            QMessageBox.warning(self, "No image found", "This folder contains no image (png, jpg, bmp, gif, webp, tiff).")
            return
        COURSES_DIR.mkdir(exist_ok=True)
        dest = unique_path(COURSES_DIR, Path(folder).name)
        dest.mkdir()
        for img in images:
            shutil.copy2(img, dest / img.name)
        self.library.refresh()
        self.open_course(dest)

    def reset(self) -> None:
        self.sources.clear()
        self.viewer.source = None
        self.library.refresh()
        self.show_library()


