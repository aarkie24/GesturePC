"""Native desktop entry point for GesturePC."""

from pathlib import Path

from PySide6.QtWidgets import QApplication

from gesturepc.camera.backends import create_pipeline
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


def run_desktop(model_path: Path, camera_index: int) -> int:
    app = QApplication([])
    app.setApplicationName("GesturePC")
    app.setStyleSheet(STYLE)
    monitor = LiveMonitor(lambda: create_pipeline(model_path, camera_index))
    monitor.setWindowTitle("GesturePC")
    monitor.resize(900, 570)
    monitor.show()
    return app.exec()
