"""Return the executable backing the foreground window, when accessible."""

import ctypes
from ctypes import wintypes


class ForegroundApplication:
    def __init__(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._foreground = user32.GetForegroundWindow
        self._window_process = user32.GetWindowThreadProcessId
        self._open_process = kernel32.OpenProcess
        self._query_image = kernel32.QueryFullProcessImageNameW
        self._close_handle = kernel32.CloseHandle
        signatures = (
            (self._foreground, [], wintypes.HWND),
            (self._window_process, [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)], wintypes.DWORD),
            (self._open_process, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
            (self._query_image, [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL),
            (self._close_handle, [wintypes.HANDLE], wintypes.BOOL),
        )
        for function, arguments, result in signatures:
            function.argtypes = arguments
            function.restype = result

    def __call__(self) -> str | None:
        window = self._foreground()
        process_id = wintypes.DWORD()
        if not window or not self._window_process(window, ctypes.byref(process_id)) or not process_id.value:
            return None
        handle = self._open_process(0x1000, False, process_id.value)
        if not handle:
            return None
        try:
            image = ctypes.create_unicode_buffer(32768)
            length = wintypes.DWORD(len(image))
            if self._query_image(handle, 0, image, ctypes.byref(length)) and self._foreground() == window:
                return image.value or None
            return None
        finally:
            self._close_handle(handle)
