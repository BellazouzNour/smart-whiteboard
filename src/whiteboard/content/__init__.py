"""Content subsystem: image viewer with zoom, lesson pages, draggable objects (see docs/subsystems/09_content.md)."""

from .layout import wrap_text
from .lesson import Lesson, LessonPage
from .lesson_renderer import LessonRenderer, LessonStyle
from .library import (
    DEFAULT_LESSON_DIRS,
    USER_LESSONS_DIR,
    LessonInfo,
    choose_folder_dialog,
    choose_pdf_dialog,
    import_folder,
    import_pdf,
    import_any,
    choose_import_dialog,
    lesson_from_folder,
    load_lesson,
    scan_lessons,
)
from .objects import DraggableObject, ObjectLayer
from .shapes import SHAPE_KINDS, draw_shape
from .resize import resize
from .viewer import ImageViewer, ViewerConfig

__all__ = [
    "DEFAULT_LESSON_DIRS",
    "USER_LESSONS_DIR",
    "DraggableObject",
    "ImageViewer",
    "Lesson",
    "LessonInfo",
    "LessonPage",
    "LessonRenderer",
    "LessonStyle",
    "ObjectLayer",
    "SHAPE_KINDS",
    "ViewerConfig",
    "draw_shape",
    "choose_folder_dialog",
    "import_folder",
    "import_pdf",
    "import_any",
    "choose_import_dialog",
    "choose_pdf_dialog",
    "lesson_from_folder",
    "load_lesson",
    "resize",
    "scan_lessons",
    "wrap_text",
]
