"""Process management and attachment"""

import ctypes
from ctypes import wintypes
import psutil
import time
import logging
from typing import Optional
from .memory import MemoryInterface

logger = logging.getLogger(__name__)

class ProcessManager:
    """Manage ff7 process attachment"""

    PROCESS_ALL_ACCESS = 0x1F0FFF
    TH32CS_SNAPMODULE = 0x00000008
    TH32CS_SNAPMODULE32 = 0x00000010

    def __init__(self, process_name: str = "ff7_en.exe") -> None:
        self.process_name = process_name
        self.process_id: Optional[int] = None
        self.process_handle: Optional[int] = None
        self.window_handle: Optional[int] = None
        self.base_address: Optional[int] = None

        self._kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        self._psapi = ctypes.WinDLL('psapi', use_last_error=True)

    def find_process(self, timeout: float = 10.0) -> Optional[int]:
        logger.info(f"looking for process: {self.process_name}")

        start_time = time.time()

        while time.time() - start_time < timeout:
            for proc in psutil.process_iter(['pid', 'name']):
                try:
                    if proc.info['name'].lower() == self.process_name.lower():
                        self.process_id = proc.info['pid']
                        logger.info(f"Found process {self.process_name} (PID: {self.process_id})")
                        return self.process_id
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            time.sleep(0.5)

        logger.error(f"Process {self.process_name} not found within {timeout}s")
        return None
        
    def open_process(self, pid: int) -> Optional[int]:
        self._kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self._kernel32.OpenProcess.restype = wintypes.HANDLE
        handle = self._kernel32.OpenProcess(
            self.PROCESS_ALL_ACCESS,
            False,
            pid
        )

        if not handle:
            error = ctypes.get_last_error()
            logger.error(f"Failed to open process {pid}: Error {error}")
            return None
        
        self.process_handle = handle
        logger.info(f"Opened process handle: {handle}")
        return handle
    
    def get_module_base_address(self, module_name: str) -> Optional[int]:
        
        if not self.process_handle:
            logger.error("No process handle available")
            return None
        
        h_modules = (wintypes.HMODULE * 1024)()
        cb_needed = wintypes.DWORD()

        success = self._psapi.EnumProcessModulesEx(
            self.process_handle,
            ctypes.byref(h_modules),
            ctypes.sizeof(h_modules),
            ctypes.byref(cb_needed),
            0x03 # LIST_MODULES_ALL
        )

        if not success:
            logger.error("EnumProcessModulesEx failed")
            return None
        
        module_count = cb_needed.value//ctypes.sizeof(wintypes.HMODULE)

        for i  in range(module_count):
            h_module = h_modules[i]

            name_buffer = ctypes.create_unicode_buffer(260)
            self._psapi.GetModuleBaseNameW(
                self.process_handle,
                h_module,
                name_buffer,
                260
            )

            if name_buffer.value.lower() == module_name.lower():
                base_addr = ctypes.cast(h_module, ctypes.c_void_p).value
                logger.info(f"Found module {module_name} at 0x{base_addr:08X}")
                return base_addr
            
        logger.error(f"Module {module_name} not found")
        return None
    
    def attach(self, timeout: float = 10.0) -> MemoryInterface:
        logger.info(f"Attempting to attach to FF7...")

        pid = self.find_process(timeout)
        if pid is None:
            raise RuntimeError(f"Could not find process {self.process_name}")

        handle = self.open_process(pid)
        if handle is None:
            raise RuntimeError(f"Could not open process {pid}")

        base_addr = self.get_module_base_address(self.process_name)
        if base_addr is None:
            raise RuntimeError(f"Could not find base address of {self.process_name}")

        self.base_address = base_addr

        # Find and store window handle once at attach time
        self.window_handle = self.get_window_handle()
        if self.window_handle is None:
            raise RuntimeError("Could not find FF7 window handle")

        memory = MemoryInterface(handle, base_addr)

        logger.info("Successfully attached to FF7")
        logger.info(f"  PID: {pid}")
        logger.info(f"  Handle: {handle}")
        logger.info(f"  Base: 0x{base_addr:08X}")
        logger.info(f"  Window: {self.window_handle}")

        return memory
    
    def dettach(self):
        if self.process_handle:
            self._kernel32.CloseHandle(self.process_handle)
            self.process_handle = None
            logger.info("Detached from process")

    def is_process_running(self) -> bool:
        if self.process_id is None:
            return False
        
        try:
            proc = psutil.Process(self.process_id)
            return proc.is_running()
        except psutil.NoSuchProcess:
            return False
    
    def get_window_handle(self) -> Optional[int]:
        """Find FF7 window handle by process ID, skipping system/IME windows"""
        if not self.process_id:
            logger.error("No process ID available")
            return None

        import win32gui
        import win32process

        SYSTEM_TITLES = {"Default IME", "MSCTFIME UI", ""}
        WS_CAPTION = 0x00C00000
        candidates = []

        def enum_callback(hwnd, _):
            if not win32gui.IsWindowVisible(hwnd):
                return True

            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid != self.process_id:
                return True

            title = win32gui.GetWindowText(hwnd)
            if title in SYSTEM_TITLES:
                return True

            rect = win32gui.GetWindowRect(hwnd)
            width = rect[2] - rect[0]
            height = rect[3] - rect[1]
            if width <= 0 or height <= 0:
                return True

            style = win32gui.GetWindowLong(hwnd, -16)  # GWL_STYLE
            candidates.append((hwnd, title, rect, style))
            return True

        win32gui.EnumWindows(enum_callback, None)

        if not candidates:
            logger.error(f"Could not find valid window handle for PID {self.process_id}")
            return None

        # Prefer window with WS_CAPTION (real main window with title bar)
        for hwnd, title, rect, style in candidates:
            if style & WS_CAPTION:
                logger.info(f"Found FF7 window: hwnd={hwnd}, title='{title}', rect={rect}")
                return hwnd

        # Fallback to first valid candidate
        hwnd, title, rect, _ = candidates[0]
        logger.info(f"Found FF7 window (fallback): hwnd={hwnd}, title='{title}', rect={rect}")
        return hwnd
        
    def __del__(self):
        self.dettach()

