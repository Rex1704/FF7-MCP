"""Low-level memory read/write interface"""

import ctypes
from ctypes import wintypes
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class MemoryInterface:
    """Interface for reading/writing FF7 process memory"""

    PROCESS_VM_READ = 0x0010
    PROCESS_VM_WRITE = 0x0020
    PROCESS_VM_OPERATION = 0x0008
    PROCESS_QUERY_INFORMATION = 0x0400

    def __init__(self, process_handle: int, base_address: int):
        
        self.process_handle = process_handle
        self.base_address = base_address
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        logger.info(f"MemoryInterface Initialized - Base: 0x{base_address:08X}")

    def _resolve_address(self, offset: int) -> int:

        if offset >= self.base_address:
            return offset
        
        return self.base_address + offset
    
    def read_bytes(self, address: int, size: int) -> Optional[bytes]:
        buffer = ctypes.create_string_buffer(size)
        bytes_read = ctypes.c_size_t()

        addr = self._resolve_address(address)

        success = self._kernel32.ReadProcessMemory(
            self.process_handle,
            ctypes.c_void_p(addr),
            buffer,
            size,
            ctypes.byref(bytes_read)
        )

        if not success or bytes_read.value != size:
            error = ctypes.get_last_error()
            logger.error(f"ReadProcessMemory failed at 0x{addr:08X}: Error {error}")
            return None
        
        return buffer.raw
    
    def write_bytes(self, address: int, data: bytes) -> bool:

        size = len(data)
        buffer = ctypes.create_string_buffer(data, size)
        bytes_written = ctypes.c_size_t()

        addr = self._resolve_address(address)

        success = self._kernel32.WriteProcessMemory(
            self.process_handle,
            ctypes.c_void_p(addr),
            buffer,
            size,
            ctypes.byref(bytes_written)
        )

        if not success or bytes_written.value != size:
            error = ctypes.get_last_error()
            logger.error(f"WriteProcessMemory failed at 0x{addr:08X}: Error {error}")
            return False
        
        return True
    

    def read_u8(self,address: int) -> int:
        data = self.read_bytes(address, 1)
        if data is None:
            return 0
        return data[0]
    
    def read_i8(self, address: int) ->int:
        data = self.read_bytes(address, 1)
        if data is None:
            return 0
        return ctypes.c_int8(data[0]).value
    
    def read_u16(self, address: int) -> int:
        data = self.read_bytes(address, 2)
        if data is None:
            return 0
        return int.from_bytes(data, byteorder='little', signed=False)
    
    def read_i16(self, address: int) -> int:
        data = self.read_bytes(address, 2)
        if data is None:
            return 0
        return int.from_bytes(data, byteorder='little', signed=True)
    
    def read_u32(self, address: int) -> int:
        data = self.read_bytes(address, 4)
        if data is None:
            return 0
        return int.from_bytes(data, byteorder='little', signed=False)
    
    def read_i32(self, address: int) -> int:
        data = self.read_bytes(address, 4)
        if data is None:
            return 0
        return int.from_bytes(data, byteorder='little', signed=True)
    
    def read_float(self, address: int) -> float:
        data = self.read_bytes(address, 4)
        if data is None:
            return 0.0
        return ctypes.c_float.from_buffer_copy(data).value
    
    def write_u8(self, address: int, value: int) -> bool:
        data = bytes([value & 0xFF])
        return self.write_bytes(address, data)
    
    def write_i8(self, address: int, value: int) -> bool:
        data = bytes([ctypes.c_int8(value).value & 0xFF])
        return self.write_bytes(address, data)
    
    def write_u16(self, address: int, value: int) -> bool:
        data = (value & 0xFFFF).to_bytes(2, byteorder='little', signed=False)
        return self.write_bytes(address, data)
    
    def write_i16(self, address: int, value: int) -> bool:
        data = value.to_bytes(2, byteorder='little', signed=True)
        return self.write_bytes(address, data)
    
    def write_u32(self, address: int, value: int) -> bool:
        data = (value & 0xFFFFFFFF).to_bytes(4, byteorder='little', signed=False)
        return self.write_bytes(address, data)
    
    def write_i32(self, address: int, value: int) -> bool:
        data = value.to_bytes(4, byteorder='little', signed=True)
        return self.write_bytes(address, data)
    
    def write_float(self, address: int, value: float) -> bool:
        data = ctypes.c_float(value)
        return self.write_bytes(address, bytes(data))
    
    def read_pointer(self, address: int) -> int:
        return self.read_u32(address)
    
    def read_pointer_chain(self, base: int, offsets: list[int]) -> int:
        addr = base
        for offset in offsets[:-1]:
            addr = self.read_pointer(addr + offset)
            if addr == 0:
                logger.warning(f"Null pointer encountered at offset 0x{offset:08X}")
                return 0
        return addr + offsets[-1]
    
    def read_array(self, address: int, element_size: int, count: int, reader_func) -> list:
        result = []

        for i in range(count):
            elem_addr = address + i * element_size
            value = reader_func(elem_addr)
            result.append(value)
        return result
    
    def dump_memory(self, address: int, size: int, bytes_per_line: int = 16) -> str:
        data = self.read_bytes(address, size)
        if data is None:
            return "Failed to read memory"
        
        lines = []
        addr = self._resolve_address(address)

        for i in range(0, len(data), bytes_per_line):
            chunk = data[i:i+bytes_per_line]
            hex_part = ' '.join(f"{b:02X}" for b in chunk)
            ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
            lines.append(f"{addr + i:08X}  {hex_part:<{bytes_per_line*3}}  {ascii_part}")
        
        return '\n'.join(lines)
    
    
        