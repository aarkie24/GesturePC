"""Dispatch the workflow action catalog on Windows."""

import ctypes
from ctypes import wintypes

from gesturepc.workflows.actions import Action, ActionKind


class MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class KeyboardInput(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class HardwareInput(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class InputData(ctypes.Union):
    _fields_ = [("mouse", MouseInput), ("keyboard", KeyboardInput), ("hardware", HardwareInput)]


class Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("data", InputData)]


INPUT_KEYBOARD = 1
KEY_UP = 0x0002
EXTENDED_KEY = 0x0001
LEFT_WIN = 0x5B
RIGHT_WIN = 0x5C
LEFT_ARROW = 0x25
RIGHT_ARROW = 0x27
PLAY_PAUSE = 0xB3

SHORTCUTS = {
    ActionKind.MINIMIZE_ALL: (LEFT_WIN, ord("M")),
    ActionKind.SNAP_LEFT: (LEFT_WIN, LEFT_ARROW),
    ActionKind.SNAP_RIGHT: (LEFT_WIN, RIGHT_ARROW),
    ActionKind.MEDIA_PLAY_PAUSE: (PLAY_PAUSE,),
}
MODIFIERS = (0x10, 0x11, 0x12, LEFT_WIN, RIGHT_WIN)
EXTENDED_KEYS = (LEFT_WIN, LEFT_ARROW, RIGHT_ARROW, PLAY_PAUSE)


class WindowsActions:
    def __init__(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._send_input = user32.SendInput
        self._send_input.argtypes = [wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int]
        self._send_input.restype = wintypes.UINT
        self._key_state = user32.GetAsyncKeyState
        self._key_state.argtypes = [ctypes.c_int]
        self._key_state.restype = ctypes.c_short

    def __call__(self, action: Action) -> None:
        if action.kind is ActionKind.OPEN_CHROME_URL:
            from gesturepc.adapters.windows.chrome import open_chrome_url

            open_chrome_url(action.url)
            return
        if action.kind is ActionKind.LAUNCH_APP:
            from gesturepc.adapters.windows.installed_apps import launch_app

            launch_app(action)
            return
        keys = SHORTCUTS[action.kind]
        if any(self._key_state(key) & 0x8000 for key in {*MODIFIERS, *keys}):
            raise RuntimeError("Release the active keyboard shortcut keys and try again")
        strokes = tuple((key, False) for key in keys) + tuple((key, True) for key in reversed(keys))
        sent = self._send(strokes)
        if sent == len(strokes):
            return

        # Balance keys pressed by this batch if Windows accepted only a prefix.
        pressed: list[int] = []
        for key, released in strokes[:sent]:
            if released:
                pressed.remove(key)
            else:
                pressed.append(key)
        released_count = self._send(tuple((key, True) for key in reversed(pressed))) if pressed else 0
        if released_count != len(pressed):
            raise RuntimeError("Windows rejected the shortcut and could not release all emitted keys")
        raise RuntimeError("Windows did not accept the full keyboard shortcut")

    def _send(self, strokes: tuple[tuple[int, bool], ...]) -> int:
        events = (Input * len(strokes))()
        for event, (key, released) in zip(events, strokes):
            flags = (KEY_UP if released else 0) | (EXTENDED_KEY if key in EXTENDED_KEYS else 0)
            event.type = INPUT_KEYBOARD
            event.data.keyboard = KeyboardInput(key, 0, flags, 0, 0)
        return self._send_input(len(events), events, ctypes.sizeof(Input))
