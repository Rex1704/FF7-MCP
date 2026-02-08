import ctypes
import time
import logging
from typing import Optional
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
logger = logging.getLogger(__name__)

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP       = 0x0002
KEYEVENTF_UNICODE     = 0x0004
KEYEVENTF_SCANCODE    = 0x0008

MAPVK_VK_TO_VSC = 0
# Correct ULONG_PTR definition (portable)
if ctypes.sizeof(ctypes.c_void_p) == 8:
    ULONG_PTR = ctypes.c_uint64
else:
    ULONG_PTR = ctypes.c_uint32

class MOUSEINPUT(ctypes.Structure):
    _fields_ = (
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    )


class KEYBDINPUT(ctypes.Structure):
    _fields_ = (
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    )


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = (
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    )


class INPUT(ctypes.Structure):
    class _INPUT(ctypes.Union):
        _fields_ = (
            ("mi", MOUSEINPUT),
            ("ki", KEYBDINPUT),
            ("hi", HARDWAREINPUT),
        )

    _anonymous_ = ("_input",)
    _fields_ = (
        ("type", wintypes.DWORD),
        ("_input", _INPUT),
    )


class KeyboardInput:
    def __init__(self, window_handle: Optional[int] = None, pm=None):
        self.hwnd = window_handle
        self.pm = pm

        user32.SendInput.argtypes = (
            wintypes.UINT,
            ctypes.POINTER(INPUT),
            ctypes.c_int,
        )
        user32.SendInput.restype = wintypes.UINT

        if self.hwnd:
            logger.info(f"Keyboard input initialized for window handle: {self.hwnd}")
        else:
            logger.warning("FF7 window not found - SendInput does not require hwnd")

    def focus_window(self) -> bool:
        if not self.hwnd:
            return False

        user32.ShowWindow(self.hwnd, 5)   # SW_SHOW
        user32.SetForegroundWindow(self.hwnd)
        return True


    def press_key(self, vk_code: int, duration: float = 0.05) -> bool:
        """
        Press and release a key using SendInput (DirectInput-safe)
        """
        try:
            # KEY DOWN
            key_down = INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(
                    wVk=vk_code,
                    wScan=0,
                    dwFlags=0,
                    time=0,
                    dwExtraInfo=0,
                )
            )
            assert self.focus_window()
            sent = user32.SendInput(
                1,
                ctypes.byref(key_down),
                ctypes.sizeof(INPUT),
            )

            if sent != 1:
                logger.error(f"SendInput KEYDOWN failed, err={ctypes.get_last_error()}")
                return False

            time.sleep(duration)

            # KEY UP
            key_up = INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(
                    wVk=vk_code,
                    wScan=0,
                    dwFlags=KEYEVENTF_KEYUP,
                    time=0,
                    dwExtraInfo=0,
                )
            )

            sent = user32.SendInput(
                1,
                ctypes.byref(key_up),
                ctypes.sizeof(INPUT),
            )

            if sent != 1:
                logger.error(f"SendInput KEYUP failed, err={ctypes.get_last_error()}")
                return False

            return True

        except Exception:
            logger.exception("SendInput exception")
            return False
