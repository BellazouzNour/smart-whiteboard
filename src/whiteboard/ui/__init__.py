"""UI subsystem: desktop, application windows, toolbars and actions (see docs/subsystems/08_ui.md)."""

from .desktop import DesktopIcon, default_icons
from .geometry import expand_rect
from .manager import UIManager
from .menu import BACK_ID, Menu, MenuItem, MenuStyle
from .screens import COLORS, SCREENS, STROKES, TOOLS, Control, DocumentCard
from .structure import default_menu_items, settings_menu_items
from .theme import LayoutCtx, Theme

__all__ = [
    "BACK_ID",
    "COLORS",
    "SCREENS",
    "STROKES",
    "TOOLS",
    "Control",
    "DesktopIcon",
    "DocumentCard",
    "LayoutCtx",
    "Menu",
    "MenuItem",
    "MenuStyle",
    "Theme",
    "UIManager",
    "default_icons",
    "default_menu_items",
    "expand_rect",
    "settings_menu_items",
]
