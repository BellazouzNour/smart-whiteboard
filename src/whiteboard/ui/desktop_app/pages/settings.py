from __future__ import annotations

from ..common import *
from ..widgets import RowButton, label, mk

# ----------------------------------------------------------------------------- settings
SETTING_CHOICES = {
    "pointer": ("Pointer size", list(POINTER_RADIUS)),
    "theme": ("Theme", list(THEMES)),
    "zoom": ("Zoom speed", list(ZOOM_STEP)),
}


class SettingsPage(QStackedWidget):
    """Two levels: the list of settings, then the choices of one setting (with a Back button).
    A right click (the 'Previous' button) goes back one level."""

    def __init__(self, main: MainWindow) -> None:
        super().__init__()
        self.main = main
        self.menu = QWidget()
        self.rows: dict[str, RowButton] = {}
        self.choice_groups: dict[str, dict[str, QPushButton]] = {}
        box = QVBoxLayout(self.menu)
        box.setContentsMargins(0, 36, 0, 36)
        box.setSpacing(14)
        box.addWidget(label("Settings", "h1"), 0, Qt.AlignmentFlag.AlignHCenter)
        for key, (title, _choices) in SETTING_CHOICES.items():
            row = RowButton(title)
            row.clicked.connect(partial(self.open, key))
            self.rows[key] = row
            box.addWidget(row, 0, Qt.AlignmentFlag.AlignHCenter)
        reset = RowButton("Reset application")
        reset.clicked.connect(partial(self.open, "reset"))
        box.addWidget(reset, 0, Qt.AlignmentFlag.AlignHCenter)
        # Three separate actions: calibrating is long and needs the projector, so starting the hand
        # tracking with the calibration already saved must not force a new one.
        self.calibration_button = RowButton("Calibrate camera and projector")
        self.calibration_button.clicked.connect(self.main.start_camera_calibration)
        box.addWidget(self.calibration_button, 0, Qt.AlignmentFlag.AlignHCenter)
        self.tracking_button = RowButton("Start hand tracking")
        self.tracking_button.clicked.connect(self.main.start_camera)
        box.addWidget(self.tracking_button, 0, Qt.AlignmentFlag.AlignHCenter)
        self.stop_button = RowButton("Stop hand tracking")
        self.stop_button.clicked.connect(self.main.stop_camera)
        box.addWidget(self.stop_button, 0, Qt.AlignmentFlag.AlignHCenter)
        self.calibration_status = label("Camera backend: inactive", "muted")
        self.calibration_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(self.calibration_status)
        box.addStretch(1)
        self.addWidget(self.menu)
        self.subs: dict[str, QWidget] = {}
        for key in SETTING_CHOICES:
            self.subs[key] = self._choice_page(key)
        self.subs["reset"] = self._reset_page()
        for w in self.subs.values():
            self.addWidget(w)

    def _header(self, lay: QVBoxLayout, title: str) -> None:
        head = QHBoxLayout()
        back = mk("Back", "back")
        back.setMinimumHeight(48)
        back.clicked.connect(self.back)
        head.addWidget(back)
        head.addStretch(1)
        lay.addLayout(head)
        lay.addWidget(label(title, "h1"), 0, Qt.AlignmentFlag.AlignHCenter)

    def _choice_page(self, key: str) -> QWidget:
        title, choices = SETTING_CHOICES[key]
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(40, 24, 40, 36)
        lay.setSpacing(12)
        self._header(lay, title)
        group = QButtonGroup(page)
        self.choice_groups[key] = {}
        for name in choices:
            b = mk(name, role="tool", checkable=True)
            b.setFixedSize(420, 62)
            b.setStyleSheet("font-size: 19px;")
            b.clicked.connect(partial(self.main.set_option, key, name))
            group.addButton(b)
            self.choice_groups[key][name] = b
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(1)
        return page

    def _reset_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(40, 24, 40, 36)
        lay.setSpacing(14)
        self._header(lay, "Reset application")
        text = label("This erases every drawing and annotation and goes back to the home page.", "muted")
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text.setStyleSheet("font-size: 18px;")
        lay.addWidget(text)
        lay.addSpacing(10)
        yes = mk("Reset now", "trash", "primary")
        yes.setFixedSize(420, 62)
        yes.clicked.connect(self.main.reset_all)
        no = mk("Cancel")
        no.setFixedSize(420, 62)
        no.clicked.connect(self.back)
        lay.addWidget(yes, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(no, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(1)
        return page

    def open(self, key: str) -> None:
        self.setCurrentWidget(self.subs[key])

    def back(self) -> None:
        if self.currentWidget() is self.menu:
            self.main.go("home")
        else:
            self.setCurrentWidget(self.menu)

    def show_menu(self) -> None:
        self.setCurrentWidget(self.menu)

    def refresh_values(self) -> None:
        for key, row in self.rows.items():
            row.value = self.main.values[key]
            row.update()
            for name, b in self.choice_groups[key].items():
                b.setChecked(name == self.main.values[key])

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.RightButton:
            self.back()


