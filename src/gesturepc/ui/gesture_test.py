"""Display recognition results without access to a desktop action port."""

from datetime import datetime

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QPushButton, QVBoxLayout, QWidget

from gesturepc.camera.pipeline import PreviewFrame
from gesturepc.gestures.matcher import StaticMatcher
from gesturepc.storage.gestures import GestureStore
from gesturepc.ui.monitor import CameraPreview, LiveMonitor


class GestureTest(QWidget):
    def __init__(self, monitor: LiveMonitor, store: GestureStore, matcher: StaticMatcher) -> None:
        super().__init__()
        self._store = store
        self._matcher = matcher
        self._shown: set[int] = set()
        self._templates = store.list_all()
        self.preview = CameraPreview()
        self.result = QLabel("No gesture detected")
        self.result.setWordWrap(True)
        self.log = QListWidget()
        self.log.setAccessibleName("Gesture detection history")
        self.camera = QPushButton(monitor.camera_button.text())
        self.camera.clicked.connect(monitor.camera_button.click)
        monitor.camera_activity_changed.connect(self._camera_changed)
        monitor.preview_received.connect(self._preview_received)

        panel = QVBoxLayout()
        panel.addWidget(QLabel("Recognition only"))
        panel.addWidget(self.result)
        panel.addWidget(QLabel("Session detections"))
        panel.addWidget(self.log, 1)
        panel.addWidget(self.camera)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.addWidget(self.preview, 3)
        layout.addLayout(panel, 2)

    @Slot()
    def reload_templates(self) -> None:
        self._templates = self._store.list_all()

    @Slot(bool)
    def _camera_changed(self, active: bool) -> None:
        self.camera.setText("Stop Camera" if active else "Start Camera")
        if not active:
            self._shown.clear()
            self.preview.show_frame(None)
            self.result.setText("No gesture detected")

    @Slot(object)
    def _preview_received(self, preview: PreviewFrame) -> None:
        if not self.isVisible():
            return
        self.preview.show_frame(preview)
        image = preview.captured.bgr
        if image is None:
            self._shown.clear()
            self.result.setText("Camera unavailable")
            return
        height, width = image.shape[:2]
        matches = self._matcher.recognize(preview.hands, width, height, self._templates)
        lines = []
        current: set[int] = set()
        for match in matches:
            label = f"{match.gesture.name} ({match.gesture.mode.value}) — {match.score:.0%} similarity"
            if match.rejection:
                lines.append(f"{match.rejection}: {label}")
            else:
                lines.append(label)
                current.add(match.gesture.id)
                if match.gesture.id not in self._shown:
                    self.log.addItem(f"{datetime.now():%H:%M:%S}  {label}")
                    self.log.scrollToBottom()
        self._shown = current
        if not current:
            lines.insert(0, "No gesture detected")
        self.result.setText("\n".join(lines))

    def hideEvent(self, event) -> None:
        self._shown.clear()
        super().hideEvent(event)
