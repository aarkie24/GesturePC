import ctypes
from unittest.mock import Mock

import pytest

from gesturepc.adapters.windows import actions
from gesturepc.workflows.actions import Action


pytestmark = pytest.mark.skipif(not hasattr(ctypes, "WinDLL"), reason="Win32 adapter")


@pytest.fixture
def fake_input(monkeypatch):
    user32 = Mock()
    user32.GetAsyncKeyState.return_value = 0
    captured = []

    def send(count, events, size):
        assert size == (40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)
        assert all(event.type == actions.INPUT_KEYBOARD for event in events)
        captured.append(tuple((event.data.keyboard.wVk, bool(event.data.keyboard.dwFlags & actions.KEY_UP)) for event in events))
        return count

    user32.SendInput.side_effect = send
    monkeypatch.setattr(ctypes, "WinDLL", lambda *args, **kwargs: user32)
    return user32, captured


@pytest.mark.parametrize(("kind", "keys"), [
    ("minimize_all", (0x5B, 0x4D)),
    ("snap_left", (0x5B, 0x25)),
    ("snap_right", (0x5B, 0x27)),
    ("media_play_pause", (0xB3,)),
])
def test_dispatch_sends_balanced_shortcut(fake_input, kind, keys):
    _, captured = fake_input
    actions.WindowsActions()(Action.from_fields(kind))
    assert captured == [tuple((key, False) for key in keys) + tuple((key, True) for key in reversed(keys))]


def test_partial_send_releases_the_emitted_prefix(fake_input):
    user32, _ = fake_input
    user32.SendInput.side_effect = [2, 2]
    with pytest.raises(RuntimeError, match="did not accept the full"):
        actions.WindowsActions()(Action.from_fields("snap_left"))
    recovery = user32.SendInput.call_args_list[1].args[1]
    assert [(item.data.keyboard.wVk, item.data.keyboard.dwFlags & actions.KEY_UP) for item in recovery] == [
        (0x25, actions.KEY_UP), (0x5B, actions.KEY_UP),
    ]


def test_physical_modifier_blocks_shortcut(fake_input):
    user32, _ = fake_input
    user32.GetAsyncKeyState.side_effect = lambda key: 0x8000 if key == 0x11 else 0
    with pytest.raises(RuntimeError, match="Release"):
        actions.WindowsActions()(Action.from_fields("snap_right"))
    user32.SendInput.assert_not_called()
