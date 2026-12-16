"""Graphs page: curves, histogram, bars, scatter. NumPy computes and draws the pixels;
Qt is used only for the text and the widgets."""
import ast
import csv
import re
from functools import partial
from pathlib import Path

import numpy as np
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
    QFileDialog,
)

from whiteboard.common.drawing import fill_rect
from whiteboard.drawing.primitives import draw_disk, draw_line

from .keyboard import KbEdit

W, H, L, R, T, B = 1600, 900, 110, 40, 60, 80
COLORS = [(47, 107, 237), (229, 57, 53), (46, 158, 91)]
FUNCS = {"sin": np.sin, "cos": np.cos, "tan": np.tan, "sqrt": np.sqrt, "exp": np.exp,
         "log": np.log, "log10": np.log10, "abs": np.abs}
OPS = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply,
       ast.Div: np.divide, ast.Pow: np.power}
KINDS = {  # name: (field layout, example, help)
    "Curves": ("math", "sin(x); x^2/10", "f(x), separated by ;"),
    "Histogram": ("123", "8 12 9 15 11 12 10 14 12", "values separated by spaces"),
    "Bars": ("abc", "A=12; B=7; C=15", "name=value, separated by ;"),
    "Scatter": ("123", "1,2; 2,3.5; 3,3; 4,5", "x,y pairs separated by ;"),
    "Lines": ("123", "1,2,5; 2,3,4; 3,3.5,2", "x,y1,y2,y3 rows separated by ; (up to 3 series)"),
}
MAX_ROWS = 300  # a file longer than this is cut (the screen could not show more anyway)


# ----------------------------------------------------------------------------- data files
def _number(cell) -> float | None:
    """A cell as a number ('3,5' and '3.5' are both accepted), or None if it is text."""
    if isinstance(cell, (int, float)) and not isinstance(cell, bool):
        return float(cell)
    try:
        return float(str(cell).strip().replace(",", "."))
    except ValueError:
        return None


def read_table(path: Path) -> list[list]:
    """Rows of a .csv (comma, semicolon or tab) or of the first sheet of an .xlsx file."""
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        try:
            from openpyxl import load_workbook
        except ImportError:
            raise ValueError("Excel support is missing: pip install openpyxl") from None
        book = load_workbook(path, read_only=True, data_only=True)
        rows = [list(r) for r in book.worksheets[0].iter_rows(values_only=True)]
        book.close()
    elif suffix in (".csv", ".txt", ".tsv"):
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.reader(text.splitlines(), dialect))
    else:
        raise ValueError("Choose a .csv or .xlsx file (an old .xls must be saved as .xlsx)")
    rows = [[("" if c is None else c) for c in r] for r in rows if any(str(c).strip() for c in r if c is not None)]
    if not rows:
        raise ValueError("The file is empty")
    return rows


def table_to_graph(rows: list[list]) -> tuple[str, str, list[str]]:
    """Choose the graph that fits the table; return (kind, data text, series names).

    1 number column            -> Histogram       label + 1 number column -> Bars
    2 number columns (x, y)    -> Scatter         3 or 4 number columns   -> Lines (x, y1..y3)
    The first row is a header when it contains text above numbers.
    """
    width = max(len(r) for r in rows)
    rows = [list(r) + [""] * (width - len(r)) for r in rows]
    header = None
    if any(_number(c) is None for c in rows[0]) and len(rows) > 1:
        header, rows = [str(c).strip() for c in rows[0]], rows[1:]
    rows = rows[:MAX_ROWS]
    is_num = [all(_number(r[j]) is not None for r in rows if str(r[j]).strip()) and
              any(str(r[j]).strip() for r in rows) for j in range(width)]
    numeric = [j for j in range(width) if is_num[j]]
    text_cols = [j for j in range(width) if not is_num[j]]
    name = lambda j: (header[j] if header and header[j] else f"column {j + 1}")  # noqa: E731
    if text_cols and numeric:  # label + value
        lab, val = text_cols[0], numeric[0]
        items = [f"{str(r[lab]).strip().replace(';', ' ').replace('=', ' ')}={_number(r[val])}"
                 for r in rows if _number(r[val]) is not None]
        return "Bars", "; ".join(items), [name(val)]
    if len(numeric) == 1:
        values = [_number(r[numeric[0]]) for r in rows if _number(r[numeric[0]]) is not None]
        return "Histogram", " ".join(f"{v:g}" for v in values), [name(numeric[0])]
    if len(numeric) == 2:
        pts = [f"{_number(r[numeric[0]]):g},{_number(r[numeric[1]]):g}" for r in rows
               if _number(r[numeric[0]]) is not None and _number(r[numeric[1]]) is not None]
        return "Scatter", "; ".join(pts), [name(numeric[1])]
    if 3 <= len(numeric) <= 4:
        cols = numeric
        pts = [",".join(f"{_number(r[j]):g}" for j in cols) for r in rows
               if all(_number(r[j]) is not None for j in cols)]
        return "Lines", "; ".join(pts), [name(j) for j in cols[1:]]
    raise ValueError("Cannot choose a graph: use 1 to 4 number columns (plus an optional label column)")


def evaluate(text: str, x: np.ndarray) -> np.ndarray:
    """Safe evaluation: only numbers, x, pi, e, + - * / ^ and the functions above."""
    text = re.sub(r"(?<![a-z\d.])(\d+(?:\.\d+)?)(?=[a-df-z(])", r"\1*", text.lower().replace("^", "**"))

    def walk(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return float(n.value)
        if isinstance(n, ast.Name) and n.id in ("x", "pi", "e"):
            return {"x": x, "pi": np.pi, "e": np.e}[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](walk(n.left), walk(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -walk(n.operand) if isinstance(n.op, ast.USub) else walk(n.operand)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCS and len(n.args) == 1:
            return FUNCS[n.func.id](walk(n.args[0]))
        raise ValueError("Unknown expression")

    with np.errstate(all="ignore"):
        return np.broadcast_to(walk(ast.parse(text, mode="eval").body), x.shape)


def plot(kind: str, data: str, lo: str, hi: str, bins: str, series_names: list[str] | None = None) -> QImage:
    img = np.full((H, W, 3), 255, np.uint8)
    names, series = [], []
    if kind == "Curves":
        a, b = float(lo), float(hi)
        if not a < b:
            raise ValueError("x min must be smaller than x max")
        x = np.linspace(a, b, 1200)
        names = [s.strip() for s in data.split(";") if s.strip()][:3]
        series = [evaluate(s, x) for s in names]
        ys = np.concatenate(series)
        ys = ys[np.isfinite(ys)]
        c, d = ys.min(), ys.max()
        p, q = np.percentile(ys, [3, 97])
        if d - c > 10 * (q - p) > 0:  # asymptotes: ignore the extreme values
            c, d = p, q
    elif kind in ("Scatter", "Lines"):
        pts = np.array([[float(v) for v in s.split(",")] for s in data.split(";") if s.strip()])
        if pts.ndim != 2 or pts.shape[1] < 2 or (kind == "Scatter" and pts.shape[1] != 2) or pts.shape[1] > 4:
            raise ValueError("Write pairs like 1,2; 3,4" if kind == "Scatter" else "Write rows like 1,2,5; 2,3,4")
        if kind == "Lines":
            pts = pts[np.argsort(pts[:, 0])]
            names = list(series_names or [f"y{j}" for j in range(1, pts.shape[1])])
        a, b = pts[:, 0].min(), pts[:, 0].max()
        c, d = pts[:, 1:].min(), pts[:, 1:].max()
    else:
        if kind == "Histogram":
            v = np.array([float(s) for s in re.split(r"[;\s]+", data.strip())])
            k = max(1, min(int(bins), 40))
            a, b = v.min(), v.max()
            if a == b:
                a, b = a - 0.5, b + 0.5
            index = np.minimum(((v - a) / (b - a) * k).astype(int), k - 1)
            heights = np.bincount(index, minlength=k).astype(float)
        else:
            items = [s.split("=") for s in data.split(";") if s.strip()]
            names = [i[0].strip() if len(i) > 1 else str(n + 1) for n, i in enumerate(items)]
            heights = np.array([float(i[-1]) for i in items])
            a, b = 0.0, float(len(items))
        c, d = min(0.0, heights.min()), max(0.0, heights.max())
    if not np.isfinite([a, b, c, d]).all():
        raise ValueError("Invalid values")
    if a == b:
        a, b = a - 1, b + 1
    if c == d:
        c, d = c - 1, d + 1
    pad = (d - c) * 0.05
    c, d = (c - pad if c != 0 else c), d + pad

    def X(v):
        return L + (v - a) / (b - a) * (W - L - R)

    def Y(v):
        return H - B - (v - c) / (d - c) * (H - T - B)

    texts = []
    for v in np.linspace(c, d, 7):
        draw_line(img, (L, Y(v)), (W - R, Y(v)), (225, 232, 242), 1)
        texts.append((QRectF(0, Y(v) - 15, L - 12, 30), f"{v:.3g}", Qt.AlignmentFlag.AlignRight))
    center = Qt.AlignmentFlag.AlignHCenter
    if kind != "Bars":
        for v in np.linspace(a, b, 9):
            draw_line(img, (X(v), T), (X(v), H - B), (225, 232, 242), 1)
            texts.append((QRectF(X(v) - 60, H - B + 10, 120, 30), f"{v:.3g}", center))
    axis_y, axis_x = Y(min(max(0, c), d)), X(a if kind in ("Bars", "Histogram") else min(max(0, a), b))
    if kind == "Curves":
        for s, color in zip(series, COLORS):
            for i in range(len(x) - 1):
                u, v = s[i], s[i + 1]
                if np.isfinite([u, v]).all() and c <= u <= d and c <= v <= d:
                    draw_line(img, (X(x[i]), Y(u)), (X(x[i + 1]), Y(v)), color, 5)
    elif kind in ("Scatter", "Lines"):
        for j in range(1, pts.shape[1]):
            color = COLORS[(j - 1) % len(COLORS)]
            if kind == "Lines":
                for i in range(len(pts) - 1):
                    draw_line(img, (X(pts[i, 0]), Y(pts[i, j])), (X(pts[i + 1, 0]), Y(pts[i + 1, j])), color, 5)
            for px, py in zip(pts[:, 0], pts[:, j]):
                draw_disk(img, (X(px), Y(py)), 9 if kind == "Scatter" else 7, color)
    else:
        step = (b - a) / len(heights)
        gap = 2 if kind == "Histogram" else int((W - L - R) / len(heights) * 0.15)
        for i, h in enumerate(heights):
            left, right = int(X(a + i * step)) + gap, int(X(a + (i + 1) * step)) - gap
            top, bottom = sorted((int(Y(h)), int(Y(0))))
            fill_rect(img, left, top, max(right - left, 1), bottom - top, COLORS[0])
            if kind == "Bars":
                texts.append((QRectF(left - gap, H - B + 10, right - left + 2 * gap, 30), names[i], center))
    draw_line(img, (L, axis_y), (W - R, axis_y), (27, 43, 68), 3)
    draw_line(img, (axis_x, T), (axis_x, H - B), (27, 43, 68), 3)

    out = QImage(img.data, W, H, 3 * W, QImage.Format.Format_RGB888).convertToFormat(QImage.Format.Format_RGB32)
    p = QPainter(out)
    f = p.font()
    f.setPixelSize(22)
    p.setFont(f)
    p.setPen(QColor("#1B2B44"))
    for rect, text, align in texts:
        p.drawText(rect, align, text)
    if kind in ("Curves", "Lines"):
        for i, name in enumerate(names[:3]):
            p.setPen(QColor(*COLORS[i]))
            p.drawText(L + 20 + i * 450, 40, ("y = " if kind == "Curves" else "") + name)
    p.end()
    return out


class GraphsPage(QWidget):
    def __init__(self, view, tools: list, mk, surface_cls) -> None:
        super().__init__()
        self.view, self.surface_cls, self.kind = view, surface_cls, "Curves"
        self.series_names: list[str] = []  # column names of an imported file
        view.placeholder = "Choose a graph type, enter the data, then press Plot"
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        top = QHBoxLayout()
        group = QButtonGroup(self)
        self.buttons = {}
        for name in KINDS:
            btn = self.buttons[name] = mk(name, role="tool", checkable=True)
            btn.clicked.connect(partial(self.select, name))
            group.addButton(btn)
            top.addWidget(btn)
        top.addStretch(1)
        imp = mk("Import CSV / Excel", "import")
        imp.clicked.connect(self.import_file)
        top.addWidget(imp)
        for w in tools:
            top.addWidget(w)
        lay.addLayout(top)
        row = QHBoxLayout()
        self.data = KbEdit("math")
        self.lo, self.hi, self.bins = KbEdit("123", "-10"), KbEdit("123", "10"), KbEdit("123", "6")
        row.addWidget(self.data, 1)
        self.extra = {}
        for key, text, edit in (("lo", "x min", self.lo), ("hi", "x max", self.hi), ("bins", "classes", self.bins)):
            self.extra[key] = (QLabel(text), edit)
            edit.setFixedWidth(90)
            for w in self.extra[key]:
                row.addWidget(w)
        go = mk("Plot", "play", "primary")
        go.clicked.connect(self.draw)
        row.addWidget(go)
        lay.addLayout(row)
        self.error = QLabel("")
        lay.addWidget(self.error)
        lay.addWidget(view, 1)
        for edit in (self.data, self.lo, self.hi, self.bins):
            edit.returnPressed.connect(self.draw)
        self.reset()

    def select(self, name: str, _checked: bool = False) -> None:
        self.kind = name
        self.series_names = []
        self.data.kb_layout, example, tip = KINDS[name]
        self.data.setText(example)
        self.data.setPlaceholderText(tip)
        self.error.setText(tip)
        for key, widgets in self.extra.items():
            for w in widgets:
                w.setVisible(name == ("Histogram" if key == "bins" else "Curves"))

    def draw(self) -> None:
        try:
            img = plot(self.kind, self.data.text(), self.lo.text(), self.hi.text(), self.bins.text(),self.series_names)
        except Exception as error:  # typing mistakes must not stop the lesson
            self.error.setText(f"Cannot plot: {error}")
            return
        self.error.setText("")
        self.view.set_surface(self.surface_cls(lambda: img), rotation=0)

    def import_file(self) -> None:
        """Read a .csv / .xlsx file, choose the graph that fits its columns and plot it."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Import data", "", "Data files (*.csv *.xlsx *.xlsm *.txt);;All files (*)")
        if not path:
            return
        try:
            rows = read_table(Path(path))
            kind, text, names = table_to_graph(rows)
        except Exception as error:
            self.error.setText(f"Cannot import {Path(path).name}: {error}")
            return
        self.select(kind)
        self.buttons[kind].setChecked(True)
        self.data.setText(text)
        self.series_names = names
        self.draw()
        if not self.error.text():
            self.error.setText(f"{Path(path).name}: shown as {kind.lower()}")

    def reset(self) -> None:
        self.buttons["Curves"].setChecked(True)
        self.select("Curves")
        self.lo.setText("-10")
        self.hi.setText("10")
        self.view.set_surface(None)
