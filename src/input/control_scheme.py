from enum import IntEnum
from typing import Literal, cast

scheme_type = Literal["keyboard", "joystick"]

class KeyboardScheme(IntEnum):
    """Keyboard Control scheme values with Virtual-Key Codes"""
    OK = 0x58           # X key
    CANCEL = 0x43       # C key
    MENU = 0x56         # V key
    UP = 0x026          # Up Arrow
    DOWN = 0x28         # Down Arrow
    LEFT = 0x25         # Left Arrow
    RIGHT = 0x27        # Right Arrow
    START = 0x42        # B key
    SWITCH = 0x2D       # Insert key
    PAGE_UP = 0x21      # Page Up key
    PAGE_DOWN = 0x22    # Page Down key
    TARGET = 0x23       # End key
    ASSIST = 0x2E       # Delete key
    CAMERA = 0x24       # Home key

class JoystickScheme(IntEnum):
    """Joystick control scheme values"""
    OK = 0
    CANCEL = 1
    MENU = 2
    UP = 3
    DOWN = 4
    LEFT = 5
    RIGHT = 6
    START = 7
    SWITCH = 8
    PAGE_UP = 9
    PAGE_DOWN = 10
    TARGET = 11
    ASSIST = 12
    CAMERA = 13

class ControlScheme:
    """Defines control scheme mappings for keyboard and joystick"""
    def __init__(self, scheme_type: scheme_type = "keyboard"):
        if scheme_type == "keyboard":
            self.scheme = KeyboardScheme
        elif scheme_type == "joystick":
            self.scheme = JoystickScheme
        else:
            raise ValueError("Invalid control scheme type")
        
        
        