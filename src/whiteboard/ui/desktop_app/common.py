"""SmartBoard - interactive teaching interface (subsystem 08, Qt version).

Run:    python run_interface.py           (add --fullscreen for the projector)
Needs:  pip install PyQt6 pymupdf         (both are in requirements.txt)

The interface only needs a pointer position and two clicks (left = "Next" button of the
remote, right = "Previous"). In ``dev`` mode the mouse and the keys n / p provide them; in
``demo`` mode the app (subsystem 10, ``app/qt_bridge.py``) moves the pointer and generates
the clicks from the hand and the remote, without any change here. ``q`` quits.

File map (read top to bottom):
    1. Surface / Source ... what can be shown and annotated (blank paper, images, PDF)
    2. AnnotView ......... the one widget that shows a page, zooms, rotates and draws on it
    3. small widgets ..... buttons, tool panel, pointer ring
    4. pages ............. Home, Draw, Courses, Images, Settings
    5. MainWindow ........ top bar, navigation, presentation mode, themes
"""
from __future__ import annotations

import re
import shutil
import sys
from functools import partial
from pathlib import Path

import numpy as np

from PyQt6.QtCore import QPointF, QRect, QRectF, QSettings, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QColor, QCursor, QFont, QGuiApplication, QIcon, QImage, QImageReader, QPainter,
    QPainterPath, QPen, QPixmap, QPolygonF, QTransform,
)
from PyQt6.QtWidgets import (
    QApplication, QButtonGroup, QFileDialog, QFrame, QGraphicsDropShadowEffect, QGridLayout,
    QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
    QPushButton, QScrollArea, QSizePolicy, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from . import theme
from .theme import THEMES, make_icon
from .graphs import GraphsPage
from .keyboard import KbEdit, Keyboard

try:  # PyMuPDF: renders the pages of a PDF and finds words in them
    import pymupdf as fitz
except ImportError:
    try:
        import fitz  # older versions
    except ImportError:
        fitz = None

# ----------------------------------------------------------------------------- constants
APP_DIR = Path(__file__).resolve().parents[4]
COURSES_DIR = APP_DIR / "courses"  # imported courses live here (PDF files, folders of images)
IMAGES_DIR = APP_DIR / "images"  # imported images live here
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff"}
IMAGE_FILTER = "Images (" + " ".join(f"*{e}" for e in sorted(IMAGE_EXT)) + ")"
PAPER_SIZE = (1600, 900)  # logical size of the drawing paper (16:9)
MAX_SIDE = 2400  # bigger images are reduced to this (keeps the annotation layer light)
PDF_SCALE = 2.0  # PDF pages are rendered at 2x (144 dpi)
MAX_UNDO = 30
DRAG_PX = 8  # a press that moves further than this is a drag, otherwise it is a click
PALETTE = ["#1B2B44", "#E53935", "#2F6BED", "#2E9E5B", "#F59E0B", "#8B5CF6", "#FACC15", "#EC4899"]
SIZES = [3, 6, 12, 22]
POINTER_RADIUS = {"Off": 0, "Small": 10, "Medium": 16, "Large": 26}
ZOOM_STEP = {"Slow": 1.25, "Normal": 1.5, "Fast": 2.0}

DRAW_TOOLS = [("pen", "Pen", "pen"), ("marker", "Marker", "marker"), ("eraser", "Eraser", "eraser"),
              ("line", "Line", "line"), ("rect", "Rectangle", "rect"), ("triangle", "Triangle", "triangle"),
              ("ellipse", "Ellipse", "ellipse")]

# Qt's own file dialog, not the system one: the pointer (hand + remote) can click in it and the
# projector shows it, because it is a normal window of the application.
FILE_DIALOG = QFileDialog.Option.DontUseNativeDialog

