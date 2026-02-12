import ctypes
import time
import logging
from typing import Optional
from ctypes import wintypes
import win32gui
import win32api
import win32con

logger = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)

KEYEVENTF_SCANCODE = 0x0008
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002

# -------------------------------------------------
# Constants
# -------------------------------------------------
# Source - https://stackoverflow.com/a/75265081
# Posted by Gerson José
# Retrieved 2026-02-09, License - CC BY-SA 4.0

# SendInput = ctypes.windll.user32.SendInput

PUL = ctypes.POINTER(ctypes.c_ulong)
class KeyBdInput(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort),
                ("wScan", ctypes.c_ushort),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", PUL)]

class HardwareInput(ctypes.Structure):
    _fields_ = [("uMsg", ctypes.c_ulong),
                ("wParamL", ctypes.c_short),
                ("wParamH", ctypes.c_ushort)]

class MouseInput(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long),
                ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong),
                ("time",ctypes.c_ulong),
                ("dwExtraInfo", PUL)]

class Input_I(ctypes.Union):
    _fields_ = [("ki", KeyBdInput),
                ("mi", MouseInput),
                ("hi", HardwareInput)]

class Input(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong),
                ("ii", Input_I)]


# -------------------------------------------------
# KeyboardInput
# -------------------------------------------------
class KeyboardInput:
    EXTENDED_KEYS = {
        0x4B, 0x4D, 0x48, 0x50,  # arrows
        0x47, 0x4F, 0x49, 0x51,  # home/end/pg
        0x52, 0x53,              # insert/delete
        0x1C,                    # numpad enter
        0x1D,                    # right ctrl
        0x38,                    # right alt
        }
    def __init__(self, window_handle: Optional[int] = None, pm=None):
        self.hwnd = window_handle
        self.pm = pm

        user32.SendInput.argtypes = (
            wintypes.UINT,
            ctypes.POINTER(Input),
            ctypes.c_int,
        )
        user32.SendInput.restype = wintypes.UINT

        if self.hwnd and user32.IsWindow(self.hwnd):
            logger.info(f"Keyboard input initialized for hwnd={self.hwnd}")
        else:
            logger.warning("FF7 window not found or invalid hwnd")

    def MoveMouse(self, x, y):
        screen_width = user32.GetSystemMetrics(0)
        screen_height = user32.GetSystemMetrics(1)
        x = 1 + int(x * 65536./screen_width) 
        y = 1 + int(y * 65536./screen_height)
        extra = ctypes.c_ulong(0)
        ii_ = Input_I()
        ii_.mi = MouseInput(x, y, 0, (0x0001 | 0x8000), 0, ctypes.pointer(extra))
        cmd = Input(ctypes.c_ulong(0), ii_)
        ctypes.windll.user32.SendInput(1, ctypes.pointer(cmd), ctypes.sizeof(cmd))

    def LeftClick(self):
        extra = ctypes.c_ulong(0)
        ii_ = Input_I()
        ii_.mi = MouseInput(0, 0, 0, 0x0002, 0, ctypes.pointer(extra))
        cmd = Input(ctypes.c_ulong(0), ii_)
        ctypes.windll.user32.SendInput(1, ctypes.pointer(cmd), ctypes.sizeof(cmd))

    def LeftRelease(self):
        extra = ctypes.c_ulong(0)
        ii_ = Input_I()
        ii_.mi = MouseInput(0, 0, 0, 0x0004, 0, ctypes.pointer(extra))
        cmd = Input(ctypes.c_ulong(0), ii_)
        ctypes.windll.user32.SendInput(1, ctypes.pointer(cmd), ctypes.sizeof(cmd))

    def mouse_click(self) -> bool:
        try:
            left, top, right, bottom = win32gui.GetWindowRect(self.hwnd)

            x = (right - left) // 2
            y = (bottom - top) // 2

            win32api.mouse_event(
                win32con.MOUSEEVENTF_LEFTDOWN,
                x,
                y,
                0,
                0
            )
            win32api.mouse_event(
                win32con.MOUSEEVENTF_LEFTUP,
                x,
                y,
                0,
                0
            )

            return True

        except Exception as e:
            logger.exception(f"Mouse click failed error: {e}")
            return False


    # -------------------------------------------------
    # Focus Window
    # -------------------------------------------------
    def focus_window(self) -> bool:
        if not self.hwnd or not user32.IsWindow(self.hwnd):
            return False

        try:
            fg_hwnd = user32.GetForegroundWindow()
            if fg_hwnd == self.hwnd:
                logger.info("ff7 already in focus")
                return True
            fg_pid = ctypes.c_int32()
            fg_thread = user32.GetWindowThreadProcessId(fg_hwnd, ctypes.byref(fg_pid))
            target_thread = user32.GetWindowThreadProcessId(self.hwnd, None)
            logger.info(f"ff7thread={target_thread}")
            logger.info(f"fgthread={fg_thread}, fgpid={fg_pid.value}")

            # Attach input queues (CRITICAL)
            if fg_thread != target_thread:
                user32.AttachThreadInput(fg_thread, target_thread, True)

            
            user32.SetForegroundWindow(self.hwnd)
            user32.BringWindowToTop(self.hwnd)
            time.sleep(0.05)
            user32.ShowWindow(self.hwnd, 5)
            user32.SetActiveWindow(self.hwnd)
            time.sleep(0.05)

            self.mouse_click()
            
            if fg_thread != target_thread:
                user32.AttachThreadInput(fg_thread, target_thread, False)


            # This is what actually "wakes" games
            # rect = wintypes.RECT()
            # if not user32.GetWindowRect(self.hwnd, ctypes.byref(rect)):
            #     logger.error("GetWindowRect failed")
            #     return False
            
            # x = (rect.left + rect.right) // 2
            # y = (rect.top + rect.bottom) // 2

            
            # self.MoveMouse(rect.left, rect.top)
            # time.sleep(0.05)
            # self.LeftClick()
            # time.sleep(0.05)
            # self.LeftRelease()
            # time.sleep(0.05)
            # user32.GetWindowThreadProcessId(user32.GetForegroundWindow(),fg_thread)
            # fg_pid = ctypes.c_int32()
            # fg_thread = user32.GetWindowThreadProcessId(fg_hwnd, ctypes.byref(fg_pid))
            # target_thread = user32.GetWindowThreadProcessId(self.hwnd, None)
            # logger.info(f"ff7thread={target_thread}")
            # logger.info(f"fgthread={fg_thread}, fgpid={fg_pid.value}")

            return True

        except Exception:
            logger.exception("Failed to focus window")
            return False

    # -------------------------------------------------
    # SendInput (scancode-based, game-safe)
    # -------------------------------------------------
    def PressKey(self, vk_code) -> bool:
        
        try:
            hexKeyCode = user32.MapVirtualKeyW(vk_code, 0)
            flags = KEYEVENTF_SCANCODE
            if hexKeyCode in self.EXTENDED_KEYS:
                flags |= KEYEVENTF_EXTENDEDKEY

            time.sleep(0.1)  # Short delay to ensure the window is focused
            extra = ctypes.c_ulong(0)
            ii_ = Input_I()
            ii_.ki = KeyBdInput( 0, hexKeyCode, flags, 0, ctypes.pointer(extra) )
            cmd = Input( ctypes.c_ulong(1), ii_ )
            result = user32.SendInput(1, ctypes.pointer(cmd), ctypes.sizeof(cmd))
            logger.info(f"Sent key: {vk_code} (scancode: {hexKeyCode}), SendInput result: {result}")
            if result != 1:
                logger.error(f"SendInput failed to send key: {hexKeyCode}, error code: {ctypes.GetLastError()}")
                return False
            time.sleep(0.1)  # Short delay to ensure the key press is registered
            if not self.ReleaseKey(hexKeyCode):  # Automatically release the key after pressing
                return False
            return True
        except Exception as e:
            logger.exception(f"Failed to press key: {vk_code} error: {e}")
            return False

    def ReleaseKey(self, hexKeyCode) -> bool:
        try:
            flags = KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP
            if hexKeyCode in self.EXTENDED_KEYS:
                flags |= KEYEVENTF_EXTENDEDKEY
            extra = ctypes.c_ulong(0)
            ii_ = Input_I()
            ii_.ki = KeyBdInput( 0, hexKeyCode, flags, 0, ctypes.pointer(extra) )
            cmd = Input( ctypes.c_ulong(1), ii_ )
            result = user32.SendInput(1, ctypes.pointer(cmd), ctypes.sizeof(cmd))
            if result != 1:
                logger.error(f"SendInput failed to release key: {hexKeyCode}, error code: {ctypes.GetLastError()}")
                return False
            return True
        except Exception as e:
            logger.exception(f"Failed to release key: {hexKeyCode} error: {e}")
            return False