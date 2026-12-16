from __future__ import annotations

from PyQt6.QtGui import QKeySequence, QShortcut

from .common import *
from .drawing import AnnotView
from .pages.courses import CoursesPage
from .pages.home_draw import DrawPage, HomePage
from .pages.images import ImagesPage
from .pages.settings import SETTING_CHOICES, SettingsPage
from .sources import Surface
from .widgets import *

# ============================================================================= 5. main window
DEFAULTS = {"pointer": "Medium", "theme": "White", "zoom": "Normal"}


class MainWindow(QMainWindow):
    NAV = [("home", "Home", "home"), ("draw", "Draw", "pen"), ("courses", "Courses", "book"),
           ("images", "Images", "image"),
           ("graphs", "Graphs", "grid"), ("settings", "Settings", "gear")]

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SmartBoard")
        self.resize(1366, 768)
        self.store = QSettings("USTHB", "SmartBoard")
        self.values = {}
        for key, default in DEFAULTS.items():
            value = self.store.value(key, default)
            self.values[key] = value if value in SETTING_CHOICES[key][1] else default
        self.presenting = False
        self._was_full = False

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.topbar = QFrame()
        self.topbar.setObjectName("topbar")
        bar = QHBoxLayout(self.topbar)
        bar.setContentsMargins(20, 12, 20, 12)
        bar.addWidget(label("SmartBoard", "h2"))
        bar.addStretch(1)
        self.nav = {}
        for key, name, icon in self.NAV:
            b = mk(name, icon, "nav", True)
            b.clicked.connect(partial(self.go, key))
            self.nav[key] = b
            bar.addWidget(b)
        switch = mk("Theme", "theme", "nav")
        switch.clicked.connect(self.toggle_theme)
        bar.addWidget(switch)
        lay.addWidget(self.topbar)

        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.pages = {"home": HomePage(self), "draw": DrawPage(self), "courses": CoursesPage(self),
                      "images": ImagesPage(self), "settings": SettingsPage(self)}
        view = AnnotView()
        self.pages["graphs"] = GraphsPage(view, [InkBar(view), *zoom_buttons(view)], mk, Surface)
        for page in self.pages.values():
            self.stack.addWidget(page)

        viewer = self.pages["courses"].viewer
        viewer.presentRequested.connect(self.start_presentation)
        viewer.exitRequested.connect(self.stop_presentation)
        viewer.view.stepRequested.disconnect()
        viewer.view.stepRequested.connect(self.step_course)

        self.keyboard = Keyboard(self)
        self.pointer = PointerOverlay(self)
        QShortcut(QKeySequence("Q"), self, activated=self.close)
        self.apply_options()
        self.go("home")

    # ------------------------------------------------------------------ navigation
    def go(self, key: str, _checked: bool = False) -> None:
        self.keyboard.hide()
        if key == "courses":
            self.pages["courses"].show_library()
        if key == "settings":
            self.pages["settings"].show_menu()
        self.stack.setCurrentWidget(self.pages[key])
        for name, b in self.nav.items():
            b.setChecked(name == key)

    # ------------------------------------------------------------------ presentation
    def start_presentation(self) -> None:
        self.keyboard.hide()
        self.presenting = True
        self._was_full = self.isFullScreen()
        self.topbar.hide()
        self.showFullScreen()
        self.pages["courses"].viewer.set_presenting(True)

    def stop_presentation(self) -> None:
        self.presenting = False
        self.pages["courses"].viewer.set_presenting(False)
        self.topbar.show()
        if not self._was_full:
            self.showNormal()

    def step_course(self, d: int) -> None:
        """'Previous' on the first page leaves the presentation (no keyboard needed)."""
        viewer = self.pages["courses"].viewer
        if self.presenting and d < 0 and viewer.index == 0:
            self.stop_presentation()
        else:
            viewer.step(d)

    # ------------------------------------------------------------------ options
    def set_option(self, key: str, value: str, _checked: bool = False) -> None:
        self.values[key] = value
        self.store.setValue(key, value)
        self.apply_options()

    def toggle_theme(self) -> None:
        names = list(THEMES)  # White -> Blue -> Dark -> White
        self.set_option("theme", names[(names.index(self.values["theme"]) + 1) % len(names)])

    def apply_options(self) -> None:
        t = THEMES[self.values["theme"]]
        theme.set_current(t)
        QApplication.instance().setStyleSheet(theme.stylesheet(t))
        refresh_icons(self)
        for view in self.findChildren(AnnotView):
            view.surround = QColor(t.surround)
            view.zoom_step = ZOOM_STEP[self.values["zoom"]]
        self.pointer.set_radius(POINTER_RADIUS[self.values["pointer"]])
        self.setCursor(Qt.CursorShape.BlankCursor if self.pointer.radius else Qt.CursorShape.ArrowCursor)
        self.pages["settings"].refresh_values()
        self.update()

    def reset_all(self) -> None:
        for key in ("draw", "courses", "images", "graphs"):
            self.pages[key].reset()
        self.go("home")

    def start_camera_calibration(self) -> None:
        """Provided by app/qt_app.py, which connects the camera and the remote."""
        
    def start_camera(self) -> None:
        """Provided by app/qt_app.py: hand tracking with the saved calibration."""

    def stop_camera(self) -> None:
        """Provided by app/qt_app.py: back to the mouse pointer."""

    # ------------------------------------------------------------------ keyboard
    def keyPressEvent(self, e) -> None:
        key, K = e.key(), Qt.Key
        page = self.stack.currentWidget()
        courses = self.pages["courses"]
        in_course = page is courses and courses.in_viewer
        if key == K.Key_Escape:
            if self.presenting:
                self.stop_presentation()
            else:
                self.go("home")
        elif in_course and key in (K.Key_Right, K.Key_PageDown):
            self.step_course(1)
        elif in_course and key in (K.Key_Left, K.Key_PageUp):
            self.step_course(-1)
        elif in_course and key == K.Key_F5:
            self.start_presentation()
        elif in_course and key == K.Key_F and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            courses.viewer.show_find()
        else:
            view = courses.viewer.view if in_course else getattr(page, "view", None)
            if view is None:
                super().keyPressEvent(e)
            elif key in (K.Key_Plus, K.Key_Equal) and view.allow_zoom:
                view.zoom_in()
            elif key == K.Key_Minus and view.allow_zoom:
                view.zoom_out()
            elif key == K.Key_0:
                view.fit()
            elif key == K.Key_R:
                view.rotate()
            else:
                super().keyPressEvent(e)
