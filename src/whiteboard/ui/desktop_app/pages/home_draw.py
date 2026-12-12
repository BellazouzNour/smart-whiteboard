from __future__ import annotations
from ..common import *
from ..drawing import AnnotView
from ..sources import PaperSource
from ..widgets import label, HomeCard, ToolPanel, mk, zoom_buttons

# ============================================================================= 4. pages


class HomePage(QWidget):
    CARDS = [
        ("draw", "Drawing", "Pen, marker, eraser, shapes, colours and sizes", "Board", "pen"),
        ("courses", "Courses", "Import PDFs or image folders, search, zoom and present", "Lesson", "book"),
        ("images", "Images", "Import images, zoom, rotate and write on them", "Media", "image"),
        ("graphs", "Graphs", "Curves, histograms, bars and scatter plots", "Maths", "grid"),
    ]

    def __init__(self, main: MainWindow) -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(56, 40, 56, 48)
        lay.setSpacing(0)
        title = label("Welcome to SmartBoard", "h1")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = label("Choose an activity to start your lesson", "muted")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet("font-size: 18px;")
        lay.addWidget(title)
        lay.addSpacing(6)
        lay.addWidget(sub)
        lay.addSpacing(34)
        row = QHBoxLayout()
        row.setSpacing(30)
        for key, ttl, text, tag, icon in self.CARDS:
            card = HomeCard(ttl, text, tag, icon)
            card.clicked.connect(partial(main.go, key))
            row.addWidget(card)
        lay.addLayout(row, 1)


class DrawPage(QWidget):
    def __init__(self, main: MainWindow) -> None:
        super().__init__()
        self.view = AnnotView()
        self.view.allow_zoom = False  # the sheet always fits the window
        self.panel = ToolPanel(self.view, DRAW_TOOLS, "pen")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(16)
        lay.addWidget(self.panel)
        lay.addWidget(self.view, 1)
        self.reset()

    def reset(self) -> None:
        self.paper = PaperSource()
        self.view.set_surface(self.paper.surface(0))


