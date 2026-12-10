import ctypes
from ctypes import wintypes
from unittest.mock import Mock

import numpy as np
import pytest

from gesturepc.adapters.windows.foreground import ForegroundApplication
from gesturepc.gestures.arbitration import choose_trigger
from gesturepc.gestures.features import PoseMode
from gesturepc.gestures.matcher import PoseMatch
from gesturepc.gestures.trigger import HoldTrigger
from gesturepc.storage.gestures import GestureStore
from gesturepc.storage.integrations import IntegrationStore
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.workflows.actions import Action, ActionKind


@pytest.fixture
def data(tmp_path):
    path = tmp_path / "gesturepc.sqlite"
    gestures = GestureStore(path)
    workflows = WorkflowStore(path)
    left = gestures.create("Left", PoseMode.LEFT, (np.ones(63),) * 3)
    right = gestures.create("Right", PoseMode.RIGHT, (np.ones(63),) * 3)
    both = gestures.create("Heart", PoseMode.BOTH, (np.ones(130),) * 3)
    base = workflows.create("Play", (Action(ActionKind.MEDIA_PLAY_PAUSE),))
    specific = workflows.create("Snap", (Action(ActionKind.SNAP_LEFT),))
    return IntegrationStore(path), left, right, both, base, specific


def test_app_exact_match_precedes_base_and_unknown_trigger_does_nothing(data):
    store, left, right, _, base, specific = data
    default = store.create((left.id,), base.id)
    app = store.create((left.id,), specific.id, "C:/apps/Editor.exe")
    assert store.resolve((left.id,), "c:\\APPS\\EDITOR.EXE") == app
    assert store.resolve((left.id,), "C:/other/Editor.exe") == default
    assert store.resolve((left.id,), None) == default
    assert store.resolve((right.id,), "c:/apps/editor.exe") is None
    assert store.create((left.id,), base.id, "c:/apps/other.exe").workflow_id == base.id


def test_simultaneous_pairs_are_order_independent_and_require_both_sides(data):
    store, left, right, both, base, specific = data
    pair = store.create((right.id, left.id), base.id)
    assert store.resolve((left.id, right.id), None) == pair
    with pytest.raises(ValueError, match="already uses"):
        store.create((left.id, right.id), specific.id)
    with pytest.raises(ValueError, match="one left-hand pose"):
        store.create((left.id, both.id), base.id)
    assert store.create((both.id,), base.id).trigger == (both.id,)


def test_second_hand_starts_fresh_hold_and_ambiguous_combined_shapes_are_suppressed(data):
    store, left, right, both, base, specific = data
    store.create((left.id,), base.id)
    store.create((left.id, right.id), specific.id, "C:/app.exe")
    store.create((both.id,), base.id, "C:/app.exe")
    now = 0
    gate = HoldTrigger(hold_ns=100, clock_ns=lambda: now)

    def update(*poses, app=None):
        matches = tuple(PoseMatch(pose, 1.0) for pose in poses)
        return gate.update(choose_trigger(matches, lambda trigger: store.resolve(trigger, app) is not None))

    assert update(left, app="C:/app.exe") is None
    now = 99
    assert update(left, right, app="C:/app.exe") is None
    now = 100
    assert update(left, right, app="C:/app.exe") is None
    now = 199
    assert update(left, right, app="C:/app.exe") == (left.id, right.id)
    assert update(left, right, both, app="C:/app.exe") is None

    assert update(left, right) is None
    now = 300
    assert update(left, right) is None
    assert update(left) is None
    now = 399
    assert update(left) is None
    now = 400
    assert update(left) == (left.id,)


@pytest.mark.skipif(not hasattr(ctypes, "WinDLL"), reason="Win32 adapter")
def test_foreground_provider_closes_handle_and_rejects_focus_change(monkeypatch):
    user32, kernel32 = Mock(), Mock()
    user32.GetForegroundWindow.side_effect = [10, 10, 10, 11]

    def process_id(window, pointer):
        ctypes.cast(pointer, ctypes.POINTER(wintypes.DWORD)).contents.value = 25
        return 1

    def query(handle, flags, buffer, length):
        buffer.value = "C:\\apps\\editor.exe"
        return True

    user32.GetWindowThreadProcessId.side_effect = process_id
    kernel32.OpenProcess.return_value = 7
    kernel32.QueryFullProcessImageNameW.side_effect = query
    monkeypatch.setattr(ctypes, "WinDLL", lambda name, **options: user32 if name == "user32" else kernel32)
    foreground = ForegroundApplication()
    assert foreground() == "C:\\apps\\editor.exe"
    assert foreground() is None
    assert kernel32.CloseHandle.call_count == 2
