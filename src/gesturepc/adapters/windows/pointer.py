"""Win32 cursor positioning and bounded left-click dispatch."""

import ctypes
from ctypes import wintypes

from gesturepc.adapters.windows.actions import Input, MouseInput


class WindowsPointer:
    def __init__(self) -> None:
        system = ctypes.WinDLL("user32", use_last_error=True)
        self._metrics = system.GetSystemMetrics
        self._metrics.argtypes = [ctypes.c_int]
        self._metrics.restype = ctypes.c_int
        self._position = system.SetCursorPos
        self._position.argtypes = [ctypes.c_int, ctypes.c_int]
        self._position.restype = wintypes.BOOL
        self._input = system.SendInput
        self._input.argtypes = [wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int]
        self._input.restype = wintypes.UINT

    def move(self, x: float, y: float) -> None:
        left, top = self._metrics(76), self._metrics(77)
        width, height = self._metrics(78), self._metrics(79)
        if width <= 0 or height <= 0 or not self._position(left + round(x * (width - 1)), top + round(y * (height - 1))):
            raise RuntimeError("Windows could not move the cursor")

    def click(self) -> None:
        events = (Input * 2)()
        events[0].data.mouse = MouseInput(0, 0, 0, 0x0002, 0, 0)
        events[1].data.mouse = MouseInput(0, 0, 0, 0x0004, 0, 0)
        sent = self._input(2, events, ctypes.sizeof(Input))
        if sent != 2:
            if sent == 1:
                self._input(1, ctypes.pointer(events[1]), ctypes.sizeof(Input))
            raise RuntimeError("Windows did not accept the full left click")
