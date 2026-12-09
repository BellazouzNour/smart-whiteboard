"""The default menu, described as data. Edit this file to change the menu."""

from __future__ import annotations

from .menu import MenuItem


def default_menu_items() -> list[MenuItem]:
    """Main menu with submenus. Actions are interpreted by ``app`` (subsystem 10)."""
    return [
        MenuItem(
            "draw",
            "Draw",
            children=[
                MenuItem("draw_open", "Open the canvas", "goto:draw"),
                MenuItem("pen_white", "White pen", "pen:white"),
                MenuItem("pen_red", "Red pen", "pen:red"),
                MenuItem("pen_blue", "Blue pen", "pen:blue"),
                MenuItem("pen_thin", "Thin line", "pen:thin"),
                MenuItem("pen_thick", "Thick line", "pen:thick"),
                MenuItem("draw_clear", "Clear drawing", "draw:clear"),
            ],
        ),
        MenuItem(
            "images",
            "Images",
            children=[
                MenuItem("image_open", "Show the image", "goto:image"),
                MenuItem("zoom_in", "Zoom in", "zoom:in"),
                MenuItem("zoom_out", "Zoom out", "zoom:out"),
                MenuItem("zoom_reset", "Original view", "zoom:reset"),
            ],
        ),
        MenuItem("lesson", "Lesson", "goto:lesson"),
    ]


def settings_menu_items() -> list[MenuItem]:
    """The Settings panel: two options, each with a submenu of choices (the submenu level required by the course)."""
    return [
        MenuItem(
            "pointer",
            "Pointer size",
            children=[
                MenuItem("pointer_small", "Small", "setting:pointer:small"),
                MenuItem("pointer_medium", "Medium", "setting:pointer:medium"),
                MenuItem("pointer_large", "Large", "setting:pointer:large"),
            ],
        ),
        MenuItem(
            "zoom_speed",
            "Zoom speed",
            children=[
                MenuItem("zoom_slow", "Slow", "setting:zoom:slow"),
                MenuItem("zoom_normal", "Normal", "setting:zoom:normal"),
                MenuItem("zoom_fast", "Fast", "setting:zoom:fast"),
            ],
        ),
    ]
