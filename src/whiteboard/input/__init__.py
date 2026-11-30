"""input subsystem (see docs/subsystems/05_input.md)."""
from .click_generator import ClickGenerator
from .events import InputSource, KeyBindings, RawKeyEvent, normalize_key
from .keyboard import WindowKeyboardInput

__all__ = ["ClickGenerator", "InputSource", "KeyBindings", "RawKeyEvent",
           "WindowKeyboardInput", "normalize_key"]