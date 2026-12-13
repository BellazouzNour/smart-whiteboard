"""Shared imports and constants of the interface (run it with: python -m whiteboard)."""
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

from whiteboard.drawing.pen import PALETTE, SIZES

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
COURSES_DIR = APP_DIR / "data" / "courses"  # imported courses live here (PDF files, folders of images)
IMAGES_DIR = APP_DIR / "data" / "images"  # imported images live here
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff"}
IMAGE_FILTER = "Images (" + " ".join(f"*{e}" for e in sorted(IMAGE_EXT)) + ")"
PAPER_SIZE = (1600, 900)  # logical size of the drawing paper (16:9)
MAX_SIDE = 2400  # bigger images are reduced to this (keeps the annotation layer light)
PDF_SCALE = 2.0  # PDF pages are rendered at 2x (144 dpi)
DRAG_PX = 8  # a press that moves further than this is a drag, otherwise it is a click
POINTER_RADIUS = {"Off": 0, "Small": 10, "Medium": 16, "Large": 26}
ZOOM_STEP = {"Slow": 1.25, "Normal": 1.5, "Fast": 2.0}

DRAW_TOOLS = [("pen", "Pen", "pen"), ("marker", "Marker", "marker"), ("eraser", "Eraser", "eraser"),
              ("line", "Line", "line"), ("rect", "Rectangle", "rect"), ("triangle", "Triangle", "triangle"),
              ("ellipse", "Ellipse", "ellipse"), ("text", "Text", "text"), ("select", "Move", "hand")]