"""On-screen keyboard, usable with the pointer and the remote only."""
from functools import partial

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

LAYOUTS = {
    "abc": ["1234567890", "azertyuiop", "qsdfghjklm", "wxcvbn'-.", "éèêàâçùîô"],
    "123": ["789;", "456,", "123-", "0.="],
    "math": [["7", "8", "9", "+", "-", "x"], ["4", "5", "6", "*", "/", "^"],
             ["1", "2", "3", "(", ")", "pi"], ["0", ".", ";", "e", "abs(", "sqrt("],
             ["sin(", "cos(", "tan(", "exp(", "log(", "log10("]],
}


class KbEdit(QLineEdit):
    """A text field that opens the keyboard when clicked."""

    def __init__(self, layout: str, text: str = "") -> None:
        super().__init__(text)
        self.kb_layout = layout

    def mousePressEvent(self, e) -> None:
        super().mousePressEvent(e)
        self.window().keyboard.open(self, self.kb_layout)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # typing goes through the virtual keyboard
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)


class Keyboard(QFrame):
    """A panel at the bottom of the main window (so the pointer ring stays visible)."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("sheet")
        self.edit = None
        box = QVBoxLayout(self)
        self.pages = {}
        top = QHBoxLayout()
        for name in LAYOUTS:
            top.addWidget(self._key(name.upper(), partial(self._show, name)))
        for text, fn in (("Space", partial(self._type, " ")), ("←", lambda: self.edit.backspace()),
                         ("Clear", lambda: self.edit.clear()), ("OK", self._ok), ("Close", self.hide)):
            top.addWidget(self._key(text, fn))
        box.addLayout(top)
        for name, rows in LAYOUTS.items():
            page = self.pages[name] = QWidget()
            lay = QVBoxLayout(page)
            lay.setContentsMargins(0, 0, 0, 0)
            for keys in rows:
                row = QHBoxLayout()
                for k in keys:
                    row.addWidget(self._key(k, partial(self._type, k)))
                lay.addLayout(row)
            box.addWidget(page)
        self.hide()

    def _key(self, text, fn) -> QPushButton:
        b = QPushButton(text)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the text field keeps the focus
        b.setMinimumHeight(46)
        b.clicked.connect(lambda _=False: fn())
        return b

    def _type(self, text: str) -> None:
        self.edit.insert(text)

    def _ok(self) -> None:
        self.hide()
        self.edit.returnPressed.emit()

    def _show(self, name: str) -> None:
        for key, page in self.pages.items():
            page.setVisible(key == name)
        self.adjustSize()
        win = self.parentWidget()
        w = min(900, win.width() - 20)
        h = self.sizeHint().height()
        self.setGeometry((win.width() - w) // 2, win.height() - h - 10, w, h)

    def open(self, edit: QLineEdit, layout: str) -> None:
        self.edit = edit
        self.show()
        self._show(layout)
        self.raise_()
