"""Native desktop entry point for GesturePC."""

from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QTabWidget

from gesturepc.camera.backends import create_pipeline
from gesturepc.gestures.matcher import StaticMatcher
from gesturepc.storage.gestures import GestureStore
from gesturepc.ui.gesture_manager import GestureManager
from gesturepc.ui.gesture_test import GestureTest
from gesturepc.ui.monitor import LiveMonitor


STYLE = """
QWidget { background: #111827; color: #e9eef8; font-size: 14px; }
QLabel#viewTitle { font-size: 26px; font-weight: 650; }
QFrame#monitorPanel { background: #172135; border: 1px solid #28364f; border-radius: 8px; }
QFrame#monitorPanel QLabel { background: transparent; }
QLabel#fieldName { color: #aab8cd; font-size: 12px; }
QPushButton { background: #305493; border: 1px solid #537bc2; border-radius: 5px; padding: 8px 10px; }
QPushButton:hover { background: #3c64a8; }
QPushButton:focus { border: 2px solid #adc8ff; }
"""


class DesktopTabs(QTabWidget):
    def __init__(self, monitor: LiveMonitor, gestures: GestureManager, gesture_test: GestureTest | None = None) -> None:
        super().__init__()
        self.monitor = monitor
        self.addTab(monitor, "Live Monitor")
        self.addTab(gestures, "Gesture Registration")
        if gesture_test is not None:
            self.addTab(gesture_test, "Gesture Testing")

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.monitor.stop_camera():
            event.accept()
        else:
            event.ignore()


def run_desktop(model_path: Path, camera_index: int) -> int:
    app = QApplication([])
    app.setApplicationName("GesturePC")
    app.setStyleSheet(STYLE)
    monitor = LiveMonitor(lambda: create_pipeline(model_path, camera_index))
    data_dir = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    data_dir.mkdir(parents=True, exist_ok=True)
    store = GestureStore(data_dir / "gesturepc.sqlite")
    gestures = GestureManager(monitor, store)
    gesture_test = GestureTest(monitor, store, StaticMatcher())
    gestures.templates_changed.connect(gesture_test.reload_templates)
    window = DesktopTabs(monitor, gestures, gesture_test)
    window.setWindowTitle("GesturePC")
    window.resize(900, 570)
    window.show()
    return app.exec()
