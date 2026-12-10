import ctypes
from ctypes import wintypes
from threading import Event
from unittest.mock import Mock

import pytest

from gesturepc.adapters.windows import hotkey


pytestmark = pytest.mark.skipif(not hasattr(ctypes, "WinDLL"), reason="Win32 adapter")


def test_listener_handles_matching_hotkey_and_unregisters(monkeypatch):
    user32, kernel32 = Mock(), Mock()
    kernel32.GetCurrentThreadId.return_value = 42
    user32.RegisterHotKey.return_value = True
    stopped, quit_message = Event(), Event()
    available = []
    first = True

    def get_message(pointer, *args):
        nonlocal first
        if first:
            first = False
            message = ctypes.cast(pointer, ctypes.POINTER(wintypes.MSG)).contents
            message.message = hotkey.WM_HOTKEY
            message.wParam = hotkey.HOTKEY_ID
            return 1
        assert quit_message.wait(timeout=5)
        return 0

    user32.GetMessageW.side_effect = get_message
    user32.PostThreadMessageW.side_effect = lambda *args: quit_message.set()
    monkeypatch.setattr(ctypes, "WinDLL", lambda name, **options: user32 if name == "user32" else kernel32)

    with hotkey.GlobalStopHotkey(stopped.set, available.append):
        assert stopped.wait(timeout=2)
        assert available == [True]

    assert available[-1] is False
    user32.UnregisterHotKey.assert_called_once_with(None, hotkey.HOTKEY_ID)


def test_registration_failure_keeps_stop_unavailable(monkeypatch):
    user32, kernel32 = Mock(), Mock()
    kernel32.GetCurrentThreadId.return_value = 42
    user32.RegisterHotKey.return_value = False
    available = []
    monkeypatch.setattr(ctypes, "WinDLL", lambda name, **options: user32 if name == "user32" else kernel32)

    with pytest.raises(RuntimeError, match="could not be registered"):
        with hotkey.GlobalStopHotkey(lambda: None, available.append):
            pytest.fail("Registration should have failed")

    assert available and not any(available)
    user32.UnregisterHotKey.assert_not_called()
