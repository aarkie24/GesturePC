import numpy as np
from PySide6.QtWidgets import QApplication

from gesturepc.adapters.windows.actions import WindowsActions
from gesturepc.camera.pipeline import CapturedFrame, HandLandmarks, PreviewFrame
from gesturepc.gestures.features import PoseMode, extract_pose
from gesturepc.gestures.matcher import StaticMatcher
from gesturepc.gestures.registration import GestureTemplate
from gesturepc.storage.gestures import GestureStore
from gesturepc.ui.desktop import DesktopTabs
from gesturepc.ui.gesture_manager import GestureManager
from gesturepc.ui.gesture_test import GestureTest
from gesturepc.ui.monitor import LiveMonitor


POINTS = tuple((0.4 + index * 0.003, 0.2 + index * 0.01, 0.0) for index in range(21))
POSE = HandLandmarks("Right", 0.9, POINTS, POINTS)


def test_static_matcher_scores_known_rejects_unknown_and_ambiguous():
    feature = extract_pose((POSE,), PoseMode.RIGHT, 160, 100)
    matcher = StaticMatcher()
    expected = GestureTemplate(1, "Right pose", PoseMode.RIGHT, (feature,) * 3)
    conflicting = GestureTemplate(2, "Similar pose", PoseMode.RIGHT, (feature,) * 3)

    (known,) = matcher.recognize((POSE,), 160, 100, [expected])
    assert known.rejection is None and known.score > 0.99
    (ambiguous,) = matcher.recognize((POSE,), 160, 100, [expected, conflicting])
    assert ambiguous.rejection == "Ambiguous match"

    opposite = GestureTemplate(3, "Other pose", PoseMode.RIGHT, (-feature,) * 3)
    (unknown,) = matcher.recognize((POSE,), 160, 100, [opposite])
    assert unknown.rejection == "Below match threshold"


def test_safe_tab_uses_matcher_logs_transitions_and_has_no_action_side_effect(tmp_path, monkeypatch):
    def desktop_call(*args):
        raise AssertionError("Safe recognition emitted desktop input")

    monkeypatch.setattr(WindowsActions, "__call__", desktop_call)
    app = QApplication.instance() or QApplication(["gesturepc-test", "-platform", "offscreen"])
    store = GestureStore(tmp_path / "test.sqlite")
    feature = extract_pose((POSE,), PoseMode.RIGHT, 160, 100)
    store.create("Right pose", PoseMode.RIGHT, (feature,) * 3)
    monitor = LiveMonitor(lambda: None)
    gestures = GestureManager(monitor, store)
    safe = GestureTest(monitor, store, StaticMatcher())
    tabs = DesktopTabs(monitor, gestures, safe)
    tabs.setCurrentWidget(safe)
    tabs.show()
    app.processEvents()
    assert [tabs.tabText(index) for index in range(tabs.count())] == ["Live Monitor", "Gesture Registration", "Gesture Testing"]

    image = np.zeros((100, 160, 3), dtype=np.uint8)
    preview = CapturedFrame(10, image)
    monitor.preview_received.emit(PreviewFrame(preview, (POSE,), 0))
    monitor.preview_received.emit(PreviewFrame(preview, (POSE,), 0))
    assert "100% similarity" in safe.result.text()
    assert safe.log.count() == 1

    monitor.preview_received.emit(PreviewFrame(preview, (), 0))
    assert safe.result.text() == "No gesture detected"
    monitor.preview_received.emit(PreviewFrame(preview, (POSE,), 0))
    assert safe.log.count() == 2
    assert tabs.close()
