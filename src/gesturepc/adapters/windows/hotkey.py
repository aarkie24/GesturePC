"""Register and listen for an emergency stop shortcut on a Win32 thread."""

import ctypes
from collections.abc import Callable
from ctypes import wintypes
from threading import Event, Lock, Thread


WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
HOTKEY_ID = 1
CTRL_ALT_SHIFT_NO_REPEAT = 0x0002 | 0x0001 | 0x0004 | 0x4000
VK_X = 0x58


class GlobalStopHotkey:
    def __init__(
        self,
        on_stop: Callable[[], None],
        set_available: Callable[[bool], None],
        *,
        modifiers: int = CTRL_ALT_SHIFT_NO_REPEAT,
        key: int = VK_X,
    ) -> None:
        self._on_stop = on_stop
        self._set_available = set_available
        self._modifiers = modifiers
        self._key = key
        self._ready = Event()
        self._closing = Event()
        self._availability_lock = Lock()
        self._thread_id: int | None = None
        self._error: Exception | None = None
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._bind_signatures()
        self._thread = Thread(target=self._listen, name="gesturepc-stop-hotkey", daemon=True)

    def __enter__(self) -> "GlobalStopHotkey":
        self._thread.start()
        if not self._ready.wait(timeout=2.0):
            self.close()
            raise RuntimeError("Emergency stop hotkey did not start")
        if self._error is not None:
            self.close()
            raise RuntimeError("Emergency stop hotkey could not be registered") from self._error
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        with self._availability_lock:
            self._closing.set()
            self._set_available(False)
        if self._thread.is_alive() and self._thread_id is not None:
            self._user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        if self._thread.ident is not None:
            self._thread.join(timeout=2.0)
        if self._thread.is_alive():
            raise RuntimeError("Emergency stop hotkey did not shut down")

    def _bind_signatures(self) -> None:
        user32 = self._user32
        message = ctypes.POINTER(wintypes.MSG)
        specifications = (
            (self._kernel32.GetCurrentThreadId, [], wintypes.DWORD),
            (user32.PeekMessageW, [message, wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT], wintypes.BOOL),
            (user32.RegisterHotKey, [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT], wintypes.BOOL),
            (user32.UnregisterHotKey, [wintypes.HWND, ctypes.c_int], wintypes.BOOL),
            (user32.GetMessageW, [message, wintypes.HWND, wintypes.UINT, wintypes.UINT], ctypes.c_int),
            (user32.PostThreadMessageW, [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM], wintypes.BOOL),
        )
        for function, argument_types, result_type in specifications:
            function.argtypes = argument_types
            function.restype = result_type

    def _listen(self) -> None:
        user32 = self._user32
        message = wintypes.MSG()
        registered = False
        try:
            user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
            self._thread_id = self._kernel32.GetCurrentThreadId()
            if self._closing.is_set():
                return
            if not user32.RegisterHotKey(None, HOTKEY_ID, self._modifiers, self._key):
                raise ctypes.WinError(ctypes.get_last_error())
            registered = True
            with self._availability_lock:
                if self._closing.is_set():
                    return
                self._set_available(True)
                self._ready.set()
            while not self._closing.is_set():
                result = user32.GetMessageW(ctypes.byref(message), None, 0, 0)
                if result < 0:
                    raise ctypes.WinError(ctypes.get_last_error())
                if result == 0:
                    break
                if message.message == WM_HOTKEY and message.wParam == HOTKEY_ID:
                    self._on_stop()
        except Exception as error:
            self._error = error
        finally:
            if registered:
                user32.UnregisterHotKey(None, HOTKEY_ID)
            self._set_available(False)
            self._ready.set()
