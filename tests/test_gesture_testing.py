from unittest.mock import MagicMock

import numpy as np
from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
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

    diagnostics = matcher.recognize((POSE,), 160, 100, [expected, conflicting, opposite], include_alternatives=True)
    assert diagnostics[0] == ambiguous
    assert {match.gesture.name: match.rejection for match in diagnostics} == {
        "Right pose": "Ambiguous match",
        "Similar pose": "Ambiguous alternative",
        "Other pose": "Below match threshold",
    }


def test_qml_testing_studio_shows_diagnostics_and_logs_transitions_safely(tmp_path, monkeypatch):
    def desktop_call(*args):
        raise AssertionError("Safe recognition emitted desktop input")

    monkeypatch.setattr(WindowsActions, "__call__", desktop_call)
    app = QApplication.instance() or QApplication(["gesturepc-test", "-platform", "offscreen"])
    store = GestureStore(tmp_path / "test.sqlite")
    feature = extract_pose((POSE,), PoseMode.RIGHT, 160, 100)
    store.create("Right pose", PoseMode.RIGHT, (feature,) * 3)
    store.create("Other pose", PoseMode.RIGHT, (-feature,) * 3)
    pipeline = MagicMock()
    pipeline.next_preview.return_value = None
    monitor = LiveMonitor(lambda: pipeline)
    gestures = GestureManager(monitor, store)
    safe = GestureTest(monitor, store, StaticMatcher())
    tabs = DesktopTabs(monitor, gestures, safe)
    tabs.resize(970, 740)
    tabs.setCurrentWidget(safe)
    tabs.show()
    app.processEvents()
    assert [tabs.tabText(index) for index in range(tabs.count())] == ["Live Monitor", "Gesture Registration", "Gesture Testing"]

    def item(name):
        control = safe.quick.rootObject().findChild(QQuickItem, name)
        assert control is not None, name
        return control

    camera = item("testingCamera")
    button_center = camera.mapToScene(QPointF(camera.width() / 2, camera.height() / 2)).toPoint()
    assert item("workflowSafetyLabel").property("text") == "Workflows disabled"
    QTest.mouseClick(safe.quick, Qt.MouseButton.LeftButton, pos=button_center)
    assert monitor.camera_active

    image = np.zeros((100, 160, 3), dtype=np.uint8)

    def deliver(stamp, hands, frame=image):
        pipeline.next_preview.return_value = PreviewFrame(CapturedFrame(stamp, frame), hands, 2_500_000)
        monitor._poll_camera()
        pipeline.next_preview.return_value = None

    deliver(0, (POSE,))
    deliver(150_000_000, (POSE,))
    app.processEvents()
    assert item("testingPreview").property("sourceSize") == QSize(160, 100)
    assert item("testingResult").property("text") == "Right pose"
    assert item("testingTracking").property("value") == "Right tracked"
    assert item("testingTrackingLatency").property("value") == "2.5 ms"
    assert item("testingMatchLatency").property("value").endswith(" ms")
    assert item("testingCandidates").property("count") == 2
    top, other = safe.readings["candidates"]
    assert top["score"] == "100%" and top["accepted"]
    assert other["decision"] == "Below match threshold"
    assert item("testingDetections").property("count") == 1
    assert item("scoreGraph").property("hasScore")
    assert len(safe.scores) == 2

    deliver(310_000_000, ())
    assert item("testingResult").property("text") == "No gesture detected"
    assert not item("testingCandidates").property("count")
    assert safe.scores[-1]["score"] is None
    deliver(440_000_000, (POSE,))
    assert item("testingDetections").property("count") == 2
    deliver(550_000_000, (), None)
    assert item("testingTracking").property("value") == "Camera unavailable"
    assert safe.scores[-1]["score"] is None

    deliver(12_000_000_000, (POSE,))
    assert len(safe.scores) == 1
    assert item("workflowSafetyLabel").property("text") == "Workflows disabled"
    QTest.mouseClick(safe.quick, Qt.MouseButton.LeftButton, pos=button_center)
    assert item("testingTracking").property("value") == "Camera off"
    assert tabs.close()
