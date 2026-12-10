from unittest.mock import MagicMock

import numpy as np
import pytest
from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from gesturepc.camera.pipeline import CapturedFrame, HandLandmarks, PreviewFrame
from gesturepc.gestures.features import PoseMode
from gesturepc.storage.gestures import GestureStore
from gesturepc.ui.desktop import DesktopTabs
from gesturepc.ui.gesture_manager import GestureManager
from gesturepc.ui.monitor import LiveMonitor


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication(["gesturepc-test", "-platform", "offscreen"])


def find_item(item, name):
    if item.objectName() == name:
        return item
    for child in item.childItems():
        result = find_item(child, name)
        if result is not None:
            return result
    return None


def test_qml_studio_records_three_holds_saves_renames_and_rejects_duplicates(tmp_path, qt_app):
    store = GestureStore(tmp_path / "gesturepc.sqlite")
    pipeline = MagicMock()
    pipeline.next_preview.return_value = None
    monitor = LiveMonitor(lambda: pipeline)
    studio = GestureManager(monitor, store)
    window = DesktopTabs(monitor, studio)
    window.resize(970, 740)
    window.setCurrentWidget(studio)
    window.show()
    qt_app.processEvents()
    pixels = np.zeros((100, 160, 3), dtype=np.uint8)
    points = tuple((0.4 + index * 0.003, 0.2 + index * 0.01, 0.0) for index in range(21))

    def item(name):
        result = find_item(studio.quick.quickWindow().contentItem(), name)
        assert result is not None, name
        return result

    def click(control):
        center = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
        QTest.mouseClick(studio.quick, Qt.MouseButton.LeftButton, pos=center)

    def deliver(*hands):
        pipeline.next_preview.return_value = PreviewFrame(CapturedFrame(1, pixels), hands, 0)
        monitor._poll_camera()
        pipeline.next_preview.return_value = None

    def finish_three_holds(*hands):
        for hold in range(3):
            click(item("recordHold"))
            assert studio.view["capturing"]
            assert not hand_picker.isEnabled()
            for _ in range(3):
                deliver(*hands)
            studio._finish_hold()
            assert studio.view["holds"] == hold + 1
            qt_app.processEvents()

    hand_picker = item("gestureHand")
    assert not item("recordHold").isEnabled()
    click(item("studioCamera"))
    assert monitor.camera_active
    right_hand = HandLandmarks("Right", 0.9, points, points)
    left_hand = HandLandmarks("Left", 0.9, points, points)
    deliver(right_hand)
    qt_app.processEvents()
    assert item("studioPreview").property("sourceSize") == QSize(160, 100)

    hand_picker.forceActiveFocus()
    QTest.keyClick(studio.quick, Qt.Key.Key_Down)
    assert studio.view["mode"] == PoseMode.RIGHT.value
    click(item("recordHold"))
    deliver(left_hand)
    studio._finish_hold()
    assert "Too few valid frames" in item("registrationFeedback").property("text")
    assert item("recordHold").isEnabled()

    click(item("recordHold"))
    deliver(right_hand)
    window.setCurrentWidget(monitor)
    assert not studio.view["capturing"]
    assert studio.view["holds"] == 0
    window.setCurrentWidget(studio)
    qt_app.processEvents()

    finish_three_holds(right_hand)
    assert item("saveGesture").isEnabled()
    assert item("gestureName").setProperty("text", "Right palm")
    click(item("saveGesture"))
    qt_app.processEvents()
    gesture = store.list_all()[0]
    assert gesture.mode is PoseMode.RIGHT
    assert item("gestureName").property("text") == ""
    assert len(studio.library[0]["hands"][0]) == 21

    click(item(f"gestureEntry{gesture.id}"))
    click(item("renameGesture"))
    rename_name = item("renameName")
    rename_name.setProperty("text", "Right pose")
    click(item("confirmRename"))
    qt_app.processEvents()
    assert store.get(gesture.id).name == "Right pose"

    finish_three_holds(right_hand)
    item("gestureName").setProperty("text", "Similar")
    click(item("saveGesture"))
    assert "too similar" in item("registrationFeedback").property("text")
    assert len(studio.library) == 1

    click(item("resetGesture"))
    hand_picker.forceActiveFocus()
    QTest.keyClick(studio.quick, Qt.Key.Key_Down)
    assert studio.view["mode"] == PoseMode.BOTH.value
    click(item("recordHold"))
    click(item("studioCamera"))
    assert not studio.view["capturing"]
    assert not item("recordHold").isEnabled()
    click(item("studioCamera"))
    deliver(left_hand, right_hand)
    finish_three_holds(left_hand, right_hand)
    item("gestureName").setProperty("text", "Both hands")
    click(item("saveGesture"))
    assert store.list_all()[-1].mode is PoseMode.BOTH
    assert len(studio.library[-1]["hands"]) == 2
    assert window.close()
