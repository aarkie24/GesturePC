"""Connect the QML Gesture Studio to static registration and saved templates."""

from pathlib import Path
import sqlite3

import numpy as np
from PySide6.QtCore import Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QHideEvent
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QVBoxLayout, QWidget

from gesturepc.camera.pipeline import PreviewFrame
from gesturepc.gestures.features import Feature, PoseMode, extract_pose
from gesturepc.gestures.registration import GestureTemplate, average_burst, validate_averages
from gesturepc.storage.gestures import GestureStore
from gesturepc.ui.monitor import HAND_CHAINS, LiveMonitor


BURST_MS = 750
MIN_SAMPLES = 3


def thumbnail(gesture: GestureTemplate) -> list:
    feature = gesture.samples[0]
    count = 2 if gesture.mode is PoseMode.BOTH else 1
    hands = feature[:count * 63].reshape(count, 21, 3)
    palm_sizes = np.linalg.norm(hands[:, 9], axis=1)
    if np.any(palm_sizes <= 1e-8):
        return []
    points = hands[:, :, :2] / palm_sizes[:, None, None]
    if count == 2:
        common_scale = feature[128:].mean()
        if common_scale <= 1e-8:
            return []
        placement = feature[126:] / common_scale
        points *= placement[2:, None, None]
        points[1] += placement[:2]
    low, high = points.min(axis=(0, 1)), points.max(axis=(0, 1))
    span = (high - low).max()
    if not np.isfinite(span) or span <= 1e-8:
        return []
    return ((points - (low + high) / 2) / span + 0.5).tolist()


class GestureManager(QWidget):
    templates_changed = Signal()
    view_changed = Signal()
    gestureSaved = Signal()

    def __init__(self, monitor: LiveMonitor, store: GestureStore) -> None:
        super().__init__()
        self._monitor, self._store = monitor, store
        self._mode = PoseMode.LEFT
        self._bursts: list[Feature] = []
        self._capture: list[Feature] | None = None
        self._templates: tuple[Feature, Feature, Feature] | None = None
        self._feedback = "Start the camera and select the hand you want to record."
        self._tone = "neutral"
        self._library: list[dict] = []
        self._reload_saved()
        self._timer = QTimer(self, singleShot=True, interval=BURST_MS)
        self._timer.timeout.connect(self._finish_hold)
        monitor.preview_received.connect(self._preview_received)
        monitor.camera_activity_changed.connect(self._camera_activity_changed)

        self.quick = QQuickWidget(self)
        self.quick.setClearColor(QColor("#101114"))
        self.quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self._frame_provider = monitor.bind_preview(self.quick)
        context = self.quick.rootContext()
        context.setContextProperty("studio", self)
        context.setContextProperty("handChains", [list(chain) for chain in HAND_CHAINS])
        self.quick.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("qml") / "GestureStudio.qml")))
        if self.quick.status() == QQuickWidget.Status.Error:
            raise RuntimeError("Unable to load Gesture Studio: " + "; ".join(error.toString() for error in self.quick.errors()))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.quick)

    @Property("QVariantList", constant=True)
    def modes(self) -> list[str]:
        return [mode.value for mode in PoseMode]

    @Property("QVariantList", notify=templates_changed)
    def library(self) -> list[dict]:
        return self._library

    @Property("QVariantMap", notify=view_changed)
    def view(self) -> dict:
        return {
            "mode": self._mode.value,
            "capturing": self._capture is not None,
            "holds": len(self._bursts),
            "ready": self._templates is not None,
            "feedback": self._feedback,
            "tone": self._tone,
        }

    def _reload_saved(self) -> None:
        self._library = [
            {"key": gesture.id, "name": gesture.name, "mode": gesture.mode.value, "hands": thumbnail(gesture)}
            for gesture in self._store.list_all()
        ]

    def _report(self, message: str, tone: str = "neutral") -> None:
        self._feedback, self._tone = message, tone
        self.view_changed.emit()

    @Slot(str)
    def chooseHand(self, hand: str) -> None:
        if self._capture is None and not self._bursts:
            self._mode = PoseMode(hand)
            self.view_changed.emit()

    @Slot()
    def recordHold(self) -> None:
        if self._capture is not None or self._templates is not None:
            return
        if not self.isVisible() or not self._monitor.presentation.frameUrl:
            return
        self._capture = []
        self._timer.start()
        self._report(f"Hold {len(self._bursts) + 1} of 3. Keep the pose steady…")

    @Slot(object)
    def _preview_received(self, preview: PreviewFrame) -> None:
        if self._capture is None:
            return
        image = preview.captured.bgr
        if image is None:
            self._interrupt_hold("Camera interrupted. Try this hold again when the preview returns.")
            return
        height, width = image.shape[:2]
        try:
            self._capture.append(extract_pose(preview.hands, self._mode, width, height))
        except ValueError:
            pass

    @Slot(bool)
    def _camera_activity_changed(self, active: bool) -> None:
        if not active:
            self._interrupt_hold("Camera stopped. Restart it and try this hold again.")

    def hideEvent(self, event: QHideEvent) -> None:
        self._interrupt_hold("Recording paused. Try this hold again.")
        super().hideEvent(event)

    def _interrupt_hold(self, message: str) -> None:
        if getattr(self, "_capture", None) is not None:
            self._timer.stop()
            self._capture = None
            self._report(message, "warning")

    @Slot()
    def _finish_hold(self) -> None:
        self._timer.stop()
        if self._capture is None:
            return
        capture, self._capture = self._capture, None
        if len(capture) < MIN_SAMPLES:
            self._report("Too few valid frames. Check the camera and hand selection, then try this hold again.", "warning")
            return
        try:
            self._bursts.append(average_burst(self._mode, capture, min_samples=MIN_SAMPLES))
        except ValueError as error:
            self._report(f"{error}. Try this hold again.", "warning")
            return
        if len(self._bursts) < 3:
            self._report("Hold captured. Release the pose before recording the next hold.")
            return
        try:
            self._templates = validate_averages(self._mode, self._bursts)
        except ValueError as error:
            self._reset_holds()
            self._report(f"{error}. Record three new holds.", "error")
            return
        self._report("All three holds matched. Name and save the gesture.", "success")

    def _reset_holds(self) -> None:
        self._timer.stop()
        self._bursts.clear()
        self._capture = None
        self._templates = None

    @Slot()
    def resetRecording(self) -> None:
        self._reset_holds()
        self._report("Ready to record the first hold.")

    @Slot(str)
    def saveGesture(self, name: str) -> None:
        if self._templates is None:
            return
        try:
            gesture = self._store.create(name, self._mode, self._templates)
        except (ValueError, sqlite3.Error) as error:
            self._report(str(error), "error")
            return
        self._reset_holds()
        self._reload_saved()
        self._report(f"Saved {gesture.name}.", "success")
        self.templates_changed.emit()
        self.gestureSaved.emit()

    @Slot(int, str, result=str)
    def renameGesture(self, gesture_id: int, name: str) -> str:
        try:
            gesture = self._store.rename(gesture_id, name)
        except (ValueError, KeyError, sqlite3.Error) as error:
            return str(error)
        self._reload_saved()
        self._report(f"Renamed to {gesture.name}.", "success")
        self.templates_changed.emit()
        return ""
