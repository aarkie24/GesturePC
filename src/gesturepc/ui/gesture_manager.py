"""Record and save three short holds in the desktop UI."""

import sqlite3

from PySide6.QtCore import QTimer, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)
from gesturepc.camera.pipeline import PreviewFrame
from gesturepc.gestures.features import Feature, PoseMode, extract_pose
from gesturepc.gestures.registration import average_burst, validate_averages
from gesturepc.storage.gestures import GestureStore
from gesturepc.ui.monitor import CameraPreview, LiveMonitor


BURST_MS = 750
MIN_SAMPLES = 3


class GestureManager(QWidget):
    templates_changed = Signal()

    def __init__(self, monitor: LiveMonitor, store: GestureStore) -> None:
        super().__init__()
        self._store = store
        self._bursts: list[Feature] = []
        self._capture: list[Feature] | None = None
        self._templates: tuple[Feature, Feature, Feature] | None = None
        self._timer = QTimer(self, singleShot=True, interval=BURST_MS)
        self._timer.timeout.connect(self._finish_hold)

        self.pose_mode = QComboBox()
        for mode in PoseMode:
            self.pose_mode.addItem(mode.value, mode.value)
        self.name = QLineEdit()
        self.record = QPushButton("Record Hold 1 of 3")
        self.camera_button = QPushButton("Start Camera")
        self.save = QPushButton("Save Gesture")
        self.reset = QPushButton("Reset Recording")
        self.rename = QPushButton("Rename Selected")
        self.feedback = QLabel("Start the camera, select the hand, then record your first hold.")
        self.feedback.setWordWrap(True)
        self.saved = QListWidget()
        self.saved.setAccessibleName("Saved gestures")
        self.preview = CameraPreview()
        self.save.setEnabled(False)

        self.record.clicked.connect(self._begin_hold)
        self.camera_button.clicked.connect(monitor.camera_button.click)
        self.reset.clicked.connect(self._clear_capture)
        self.save.clicked.connect(self._save_pose)
        self.rename.clicked.connect(self._rename_selected)
        self.saved.currentItemChanged.connect(lambda: self.rename.setEnabled(self.saved.currentItem() is not None))
        monitor.preview_received.connect(self._preview_received)
        monitor.camera_activity_changed.connect(self._camera_activity_changed)

        form = QFormLayout()
        form.addRow("Name", self.name)
        form.addRow("Hand", self.pose_mode)
        panel = QVBoxLayout()
        panel.addLayout(form)
        panel.addWidget(self.camera_button)
        panel.addWidget(self.record)
        panel.addWidget(self.save)
        panel.addWidget(self.reset)
        panel.addWidget(self.feedback)
        panel.addWidget(QLabel("Saved gestures"))
        panel.addWidget(self.saved, 1)
        panel.addWidget(self.rename)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.addWidget(self.preview, 3)
        layout.addLayout(panel, 2)
        self._reload_saved()

    @property
    def _mode(self) -> PoseMode:
        return PoseMode(self.pose_mode.currentData())

    def _reload_saved(self) -> None:
        self.saved.clear()
        for gesture in self._store.list_all():
            item = QListWidgetItem(f"{gesture.name} · {gesture.mode.value}")
            item.setData(Qt.ItemDataRole.UserRole, gesture.id)
            self.saved.addItem(item)
        self.rename.setEnabled(False)

    @Slot(bool)
    def _camera_activity_changed(self, active: bool) -> None:
        self.camera_button.setText("Stop Camera" if active else "Start Camera")
        if not active:
            self.preview.show_frame(None)

    @Slot()
    def _begin_hold(self) -> None:
        self.pose_mode.setEnabled(False)
        self.record.setEnabled(False)
        self.feedback.setText(f"Hold {len(self._bursts) + 1} of 3. Keep the pose steady…")
        self._capture = []
        self._timer.start()

    @Slot(object)
    def _preview_received(self, preview: PreviewFrame) -> None:
        if self.isVisible():
            self.preview.show_frame(preview)
        image = preview.captured.bgr
        if self._capture is None or image is None:
            return
        height, width = image.shape[:2]
        try:
            self._capture.append(extract_pose(preview.hands, self._mode, width, height))
        except ValueError:
            pass

    @Slot()
    def _finish_hold(self) -> None:
        self._timer.stop()
        if self._capture is None:
            return
        capture, self._capture = self._capture, None
        if len(capture) < MIN_SAMPLES:
            self.pose_mode.setEnabled(not self._bursts)
            self.record.setEnabled(True)
            self.feedback.setText("Too few valid frames. Check the camera and hand selection, then try this hold again.")
            return
        try:
            average = average_burst(self._mode, capture, min_samples=MIN_SAMPLES)
        except ValueError as error:
            self.pose_mode.setEnabled(not self._bursts)
            self.record.setEnabled(True)
            self.feedback.setText(f"{error}. Try this hold again.")
            return
        self._bursts.append(average)
        if len(self._bursts) < 3:
            self.record.setEnabled(True)
            self.record.setText(f"Record Hold {len(self._bursts) + 1} of 3")
            self.feedback.setText("Hold captured. Release the pose before recording the next hold.")
            return

        try:
            self._templates = validate_averages(self._mode, self._bursts)
        except ValueError as error:
            self._clear_capture()
            self.feedback.setText(f"{error}. Record three new holds.")
            return
        self.record.setText("3 Holds Recorded")
        self.save.setEnabled(True)
        self.feedback.setText("All three holds matched. Name and save the gesture.")

    @Slot()
    def _clear_capture(self) -> None:
        self._timer.stop()
        self._bursts.clear()
        self._capture = None
        self._templates = None
        self.pose_mode.setEnabled(True)
        self.record.setEnabled(True)
        self.record.setText("Record Hold 1 of 3")
        self.save.setEnabled(False)
        self.feedback.setText("Ready to record the first hold.")

    @Slot()
    def _save_pose(self) -> None:
        if self._templates is None:
            return
        try:
            gesture = self._store.create(self.name.text(), self._mode, self._templates)
        except (ValueError, sqlite3.Error) as error:
            self.feedback.setText(str(error))
            return
        self._clear_capture()
        self.name.clear()
        self._reload_saved()
        self.feedback.setText(f"Saved {gesture.name}.")
        self.templates_changed.emit()

    @Slot()
    def _rename_selected(self) -> None:
        item = self.saved.currentItem()
        if item is None:
            return
        gesture_id = item.data(Qt.ItemDataRole.UserRole)
        name, accepted = QInputDialog.getText(self, "Rename Gesture", "New name")
        if accepted:
            try:
                self._store.rename(gesture_id, name)
            except (ValueError, KeyError, sqlite3.Error) as error:
                self.feedback.setText(str(error))
                return
            self._reload_saved()
            self.templates_changed.emit()
