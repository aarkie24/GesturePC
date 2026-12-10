"""Present safe recognition, candidate diagnostics, and sampled score history."""

from collections import deque
from datetime import datetime
from pathlib import Path
from time import perf_counter_ns

from PySide6.QtCore import Property, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QHideEvent
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QVBoxLayout, QWidget

from gesturepc.camera.pipeline import PreviewFrame
from gesturepc.gestures.matcher import PoseMatch, StaticMatcher
from gesturepc.storage.gestures import GestureStore
from gesturepc.ui.monitor import LiveMonitor


GRAPH_WINDOW_NS = 10_000_000_000
GRAPH_SAMPLE_NS = 100_000_000


class GestureTest(QWidget):
    readings_changed = Signal()
    scores_changed = Signal()
    detections_changed = Signal()

    def __init__(self, monitor: LiveMonitor, store: GestureStore, matcher: StaticMatcher) -> None:
        super().__init__()
        self._store = store
        self._matcher = matcher
        self._shown: set[int] = set()
        self._templates = store.list_all()
        self._detections: list[dict] = []
        self._samples: deque[tuple[int, float | None]] = deque(maxlen=128)
        self._readings = self._idle_readings("Camera off")
        monitor.camera_activity_changed.connect(self._camera_changed)
        monitor.preview_received.connect(self._preview_received)

        self.quick = QQuickWidget(self)
        self.quick.setClearColor(QColor("#101114"))
        self.quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self._frame_provider = monitor.bind_preview(self.quick)
        self.quick.rootContext().setContextProperty("testingStudio", self)
        self.quick.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("qml") / "TestingStudio.qml")))
        if self.quick.status() == QQuickWidget.Status.Error:
            raise RuntimeError("Unable to load Testing Studio: " + "; ".join(error.toString() for error in self.quick.errors()))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.quick)

    @Property("QVariantMap", notify=readings_changed)
    def readings(self) -> dict:
        return self._readings

    @Property("QVariantList", notify=scores_changed)
    def scores(self) -> list[dict]:
        if not self._samples:
            return []
        newest = self._samples[-1][0]
        return [{"age": (newest - stamp) / 1_000_000_000, "score": score} for stamp, score in self._samples]

    @Property("QVariantList", notify=detections_changed)
    def detections(self) -> list[dict]:
        return self._detections

    @Slot()
    def reload_templates(self) -> None:
        self._templates = self._store.list_all()

    @staticmethod
    def _idle_readings(tracking: str) -> dict:
        return {"tracking": tracking, "handCount": 0, "trackingMs": "", "matchingMs": "",
                "result": "No gesture detected", "accepted": False, "candidates": []}

    @Slot(bool)
    def _camera_changed(self, active: bool) -> None:
        self._shown.clear()
        self._readings = self._idle_readings("Waiting for camera" if active else "Camera off")
        self.readings_changed.emit()
        if active:
            self._samples.clear()
            self.scores_changed.emit()

    def _append_score(self, stamp: int, score: float | None) -> None:
        if self._samples:
            last_stamp, previous = self._samples[-1]
            if stamp < last_stamp:
                self._samples.clear()
            elif stamp - last_stamp < GRAPH_SAMPLE_NS and (score is None) == (previous is None):
                return
        self._samples.append((stamp, score))
        while stamp - self._samples[0][0] > GRAPH_WINDOW_NS:
            self._samples.popleft()
        self.scores_changed.emit()

    def _record_detections(self, accepted: list[PoseMatch]) -> None:
        recent = [
            {"time": datetime.now().strftime("%H:%M:%S"), "name": match.gesture.name,
             "hand": match.gesture.mode.value, "score": f"{match.score:.0%}"}
            for match in accepted if match.gesture.id not in self._shown
        ]
        if recent:
            self._detections = [*recent, *self._detections][:60]
            self.detections_changed.emit()
        self._shown = {match.gesture.id for match in accepted}

    @Slot(object)
    def _preview_received(self, preview: PreviewFrame) -> None:
        if not self.isVisible():
            return
        image = preview.captured.bgr
        if image is None:
            self._shown.clear()
            self._readings = self._idle_readings("Camera unavailable")
            self.readings_changed.emit()
            self._append_score(preview.captured.timestamp_ns, None)
            return

        height, width = image.shape[:2]
        start = perf_counter_ns()
        matches = self._matcher.recognize(preview.hands, width, height, self._templates, include_alternatives=True)
        matching_ms = (perf_counter_ns() - start) / 1_000_000
        ordered = sorted(matches, key=lambda match: (match.rejection is not None, -match.score, match.gesture.id))
        accepted = [match for match in ordered if match.rejection is None]
        tracked_sides = {hand.side for hand in preview.hands}
        hands = " + ".join(side for side in ("Left", "Right") if side in tracked_sides)
        self._readings = {
            "tracking": f"{hands} tracked" if hands else "No hands tracked",
            "handCount": len(preview.hands),
            "trackingMs": f"{preview.latency_ns / 1_000_000:.1f} ms",
            "matchingMs": f"{matching_ms:.1f} ms",
            "result": " + ".join(match.gesture.name for match in accepted) if accepted else "No gesture detected",
            "accepted": bool(accepted),
            "candidates": [
                {"name": match.gesture.name, "hand": match.gesture.mode.value, "score": f"{match.score:.0%}",
                 "fraction": match.score, "decision": match.rejection or "Accepted", "accepted": match.rejection is None}
                for match in ordered
            ],
        }
        self.readings_changed.emit()
        self._append_score(preview.captured.timestamp_ns, max((match.score for match in matches), default=None))
        self._record_detections(accepted)

    def hideEvent(self, event: QHideEvent) -> None:
        if hasattr(self, "_shown"):
            self._shown.clear()
        super().hideEvent(event)
