"""UI subsystem: menus, submenus, hit-testing, actions (see docs/subsystems/08_ui.md)."""

from .geometry import expand_rect
from .manager import UIManager
from .menu import BACK_ID, Menu, MenuItem, MenuStyle
from .structure import default_menu_items

__all__ = [
    "BACK_ID",
    "Menu",
    "MenuItem",
    "MenuStyle",
    "UIManager",
    "default_menu_items",
    "expand_rect",
]
