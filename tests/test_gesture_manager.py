import numpy as np
import pytest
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


def test_three_holds_save_selected_hand_and_reject_duplicate(tmp_path, qt_app):
    store = GestureStore(tmp_path / "gesturepc.sqlite")
    monitor = LiveMonitor(lambda: pytest.fail("Camera must not start in this test"))
    gestures = GestureManager(monitor, store)
    window = DesktopTabs(monitor, gestures)
    window.setCurrentWidget(gestures)
    window.show()
    qt_app.processEvents()
    gestures.pose_mode.setCurrentText(PoseMode.RIGHT.value)
    pixels = np.zeros((100, 160, 3), dtype=np.uint8)
    points = tuple((0.4 + index * 0.003, 0.2 + index * 0.01, 0.0) for index in range(21))

    def finish_three_holds():
        for _ in range(3):
            gestures.record.click()
            assert not gestures.pose_mode.isEnabled()
            for _ in range(3):
                pose = HandLandmarks("Right", 0.9, points, points)
                monitor.preview_received.emit(PreviewFrame(CapturedFrame(1, pixels), (pose,), 0))
            gestures._finish_hold()

    gestures.record.click()
    wrong_hand = HandLandmarks("Left", 0.9, points, points)
    monitor.preview_received.emit(PreviewFrame(CapturedFrame(1, pixels), (wrong_hand,), 0))
    gestures._finish_hold()
    assert "Too few valid frames" in gestures.feedback.text()
    assert gestures.record.isEnabled()

    finish_three_holds()
    assert gestures.save.isEnabled()
    gestures.name.setText("Right palm")
    gestures.save.click()
    assert gestures.saved.count() == 1
    assert store.list_all()[0].mode is PoseMode.RIGHT

    finish_three_holds()
    gestures.name.setText("Similar")
    gestures.save.click()
    assert "too similar" in gestures.feedback.text()
    assert gestures.saved.count() == 1
    assert window.close()
