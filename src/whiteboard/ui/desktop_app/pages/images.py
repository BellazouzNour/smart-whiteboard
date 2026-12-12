from __future__ import annotations
from ..common import *
from ..sources import natural_key, list_images, unique_path
from ..drawing import AnnotView
from ..sources import ImageFileSource
from ..widgets import mk, label, font, RowButton, zoom_buttons, InkBar

# ----------------------------------------------------------------------------- images
class ImagesPage(QWidget):
    def __init__(self, main: MainWindow) -> None:
        super().__init__()
        self.sources: dict[Path, ImageFileSource] = {}
        self.view = AnnotView()
        self.view.placeholder = "Import an image to start"
        self.tools = InkBar(self.view)

        bar_frame = QFrame()
        bar_frame.setObjectName("panel")
        bar = QHBoxLayout(bar_frame)
        bar.setContentsMargins(12, 8, 12, 8)
        bar.setSpacing(8)
        imp = mk("Import images", "import", "primary")
        imp.setMinimumHeight(44)
        imp.clicked.connect(self.import_images)
        self.name = label("", "h2")
        self.name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        bar.addWidget(imp)
        bar.addWidget(self.name, 1)
        bar.addWidget(self.tools)
        bar.addSpacing(8)
        for b in zoom_buttons(self.view):
            bar.addWidget(b)

        self.strip = QListWidget()
        self.strip.setFlow(QListWidget.Flow.LeftToRight)
        self.strip.setWrapping(False)
        self.strip.setIconSize(QSize(150, 96))
        self.strip.setFixedHeight(126)
        self.strip.setMovement(QListWidget.Movement.Static)
        self.strip.setSpacing(6)
        self.strip.itemClicked.connect(lambda item: self.show_image(Path(item.data(Qt.ItemDataRole.UserRole))))

        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(bar_frame)
        right.addWidget(self.view, 1)
        right.addWidget(self.strip)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(16)
        lay.addLayout(right, 1)
        self.refresh()

    def refresh(self) -> None:
        IMAGES_DIR.mkdir(exist_ok=True)
        self.strip.clear()
        paths = list_images(IMAGES_DIR)
        for path in paths:
            reader = QImageReader(str(path))
            reader.setAutoTransform(True)
            reader.setScaledSize(reader.size().scaled(150, 96, Qt.AspectRatioMode.KeepAspectRatio))
            item = QListWidgetItem(QIcon(QPixmap.fromImage(reader.read())), "")
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            self.strip.addItem(item)
        self.strip.setVisible(bool(paths))

    def import_images(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Import images", "", IMAGE_FILTER, options=FILE_DIALOG)
        if not files:
            return
        IMAGES_DIR.mkdir(exist_ok=True)
        first = None
        for f in files:
            dest = unique_path(IMAGES_DIR, Path(f).name)
            shutil.copy2(f, dest)
            first = first or dest
        self.refresh()
        self.show_image(first)

    def show_image(self, path: Path) -> None:
        src = self.sources.get(path)
        if src is None:
            src = self.sources[path] = ImageFileSource([path], path.stem)
        self.view.set_surface(src.surface(0), rotation=0)
        self.name.setText(path.stem)
        for i in range(self.strip.count()):
            if self.strip.item(i).data(Qt.ItemDataRole.UserRole) == str(path):
                self.strip.setCurrentRow(i)

    def reset(self) -> None:
        self.sources.clear()
        self.view.set_surface(None, rotation=0)
        self.name.setText("")
        self.refresh()


