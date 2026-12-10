"""Camera controls and presentation state for the QML Live Monitor."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from threading import Lock

from PySide6.QtCore import QObject, QPointF, Property, QRectF, QSize, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QCloseEvent, QImage, QPainter, QPen
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QVBoxLayout, QWidget

from gesturepc.camera.pipeline import CameraPipeline, HandLandmarks, PreviewFrame


HAND_CHAINS = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12), (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (0, 17))


def preview_image(preview: PreviewFrame | None) -> QImage:
    if preview is None or preview.captured.bgr is None:
        return QImage()
    frame = preview.captured.bgr
    height, width = frame.shape[:2]
    return QImage(frame.data, width, height, frame.strides[0], QImage.Format.Format_BGR888).copy()


def paint_landmarks(painter: QPainter, target: QRectF, hands: tuple[HandLandmarks, ...]) -> None:
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    for hand in hands:
        if len(hand.image_points) != 21:
            continue
        points = [QPointF(target.x() + x * target.width(), target.y() + y * target.height()) for x, y, _ in hand.image_points]
        scale = max(1.0, target.width() / 520)
        painter.setPen(QPen(QColor("#B8A7FF"), 2 * scale))
        for chain in HAND_CHAINS:
            for start, end in zip(chain, chain[1:]):
                painter.drawLine(points[start], points[end])
        painter.setBrush(QColor("#E7DFFF"))
        for point in points:
            painter.drawEllipse(point, 2.5 * scale, 2.5 * scale)


class PreviewBuffer:
    def __init__(self) -> None:
        self._image = QImage()
        self._lock = Lock()

    def publish(self, frame: QImage) -> None:
        with self._lock:
            self._image = frame

    def latest(self) -> QImage:
        with self._lock:
            return QImage(self._image)


class FrameProvider(QQuickImageProvider):
    def __init__(self, buffer: PreviewBuffer) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._buffer = buffer

    def requestImage(self, image_id: str, size: QSize, requested_size: QSize) -> QImage:
        image = self._buffer.latest()
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image


class MonitorState(QObject):
    state_changed = Signal()
    frame_changed = Signal()
    camera_requested = Signal()
    live_requested = Signal()
    landmarks_requested = Signal()

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._state = {
            "cameraActive": False, "cameraStatus": "Camera off", "hands": "No hands tracked",
            "resolution": "", "latency": "", "landmarks": True,
            "live": False, "liveAvailable": False, "feedback": "", "cursor": "Cursor off",
            "gesture": "No gesture", "gestureDetail": "", "recognitionTone": "neutral",
            "application": "No active application", "contextDetail": "",
            "workflow": "No workflow yet", "workflowDetail": "", "workflowTone": "neutral", "events": [],
        }
        self._frame_url = ""

    @Property("QVariantMap", notify=state_changed)
    def state(self) -> dict:
        return self._state

    @Property(str, notify=frame_changed)
    def frameUrl(self) -> str:
        return self._frame_url

    def update(self, **changes) -> None:
        if any(self._state[key] != value for key, value in changes.items()):
            self._state.update(changes)
            self.state_changed.emit()

    def frame(self, url: str) -> None:
        if url != self._frame_url:
            self._frame_url = url
            self.frame_changed.emit()

    def log(self, category: str, text: str, tone: str = "neutral") -> None:
        event = {"time": datetime.now().strftime("%H:%M:%S"), "category": category, "text": text, "tone": tone}
        self.update(events=[event, *self._state["events"][:19]])

    @Slot()
    def toggleCamera(self) -> None:
        self.camera_requested.emit()

    @Slot()
    def toggleLive(self) -> None:
        self.live_requested.emit()

    @Slot()
    def toggleLandmarks(self) -> None:
        self.landmarks_requested.emit()


class LiveMonitor(QWidget):
    preview_received = Signal(object)
    camera_activity_changed = Signal(bool)

    def __init__(self, make_pipeline: Callable[[], CameraPipeline]) -> None:
        super().__init__()
        self._make_pipeline = make_pipeline
        self._pipeline: CameraPipeline | None = None
        self._timer = QTimer(self, interval=33)
        self._timer.timeout.connect(self._poll_camera)
        self._last_preview: PreviewFrame | None = None
        self._revision = 0
        self.presentation = MonitorState(self)
        self.presentation.camera_requested.connect(self.toggle_camera)
        self.presentation.landmarks_requested.connect(self._toggle_landmarks)
        self._preview_buffer = PreviewBuffer()
        self.quick = QQuickWidget(self)
        self.quick.setClearColor(QColor("#101114"))
        self.quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self._frames = self.bind_preview(self.quick)
        self.quick.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("qml") / "LiveMonitor.qml")))
        if self.quick.status() == QQuickWidget.Status.Error:
            raise RuntimeError("Unable to load Live Monitor: " + "; ".join(error.toString() for error in self.quick.errors()))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.quick)

    def bind_preview(self, widget: QQuickWidget) -> FrameProvider:
        provider = FrameProvider(self._preview_buffer)
        widget.engine().addImageProvider("gesturepc-camera", provider)
        widget.rootContext().setContextProperty("monitorState", self.presentation)
        return provider

    @property
    def camera_active(self) -> bool:
        return self._pipeline is not None

    @Slot()
    def toggle_camera(self) -> None:
        if self._pipeline is not None:
            self.stop_camera()
            return
        try:
            pipeline = self._make_pipeline()
            pipeline.__enter__()
        except (OSError, RuntimeError, ValueError) as error:
            self._set_status(f"Camera error: {error}")
            self.presentation.log("Camera", "Camera could not start", "error")
            return
        self._pipeline = pipeline
        self.presentation.update(cameraActive=True)
        self._set_status("Starting camera…")
        self._timer.start()
        self.presentation.log("Camera", "Camera started")
        self.camera_activity_changed.emit(True)

    def stop_camera(self) -> bool:
        self._timer.stop()
        if self._pipeline is not None:
            try:
                self._pipeline.close()
            except RuntimeError as error:
                self._set_status(str(error))
                return False
            self.presentation.log("Camera", "Camera stopped")
        self._pipeline = None
        self.presentation.update(cameraActive=False)
        self._set_status("Camera off")
        self.camera_activity_changed.emit(False)
        return True

    @Slot()
    def _poll_camera(self) -> None:
        if self._pipeline is None:
            return
        try:
            preview = self._pipeline.next_preview(timeout=0)
        except RuntimeError as error:
            if self.stop_camera():
                self._set_status(str(error))
            return
        if preview is None:
            return
        self.preview_received.emit(preview)
        if preview.captured.bgr is None:
            self._set_status("Camera unavailable. Retrying…")
            return
        self._last_preview = preview
        count = len(preview.hands)
        height, width = preview.captured.bgr.shape[:2]
        self.presentation.update(
            cameraStatus="Camera running", hands=f"{count} {'hand' if count == 1 else 'hands'} tracked",
            latency=f"{preview.latency_ns / 1_000_000:.1f} ms", resolution=f"{width} × {height}",
        )
        self._publish_preview()

    def _set_status(self, status: str) -> None:
        self._last_preview = None
        self._publish_preview()
        self.presentation.update(cameraStatus=status, hands="No hands tracked", latency="", resolution="",
                                 gesture="No gesture", gestureDetail="", recognitionTone="neutral")

    @Slot()
    def _toggle_landmarks(self) -> None:
        self.presentation.update(landmarks=not self.presentation.state["landmarks"])
        self._publish_preview()

    def _publish_preview(self) -> None:
        image = preview_image(self._last_preview)
        if self._last_preview is not None and not image.isNull() and self.presentation.state["landmarks"]:
            image = image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            painter = QPainter(image)
            paint_landmarks(painter, QRectF(image.rect()), self._last_preview.hands)
            painter.end()
        self._preview_buffer.publish(image)
        self._revision += 1
        self.presentation.frame("" if image.isNull() else f"image://gesturepc-camera/live/{self._revision}")

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.stop_camera():
            event.accept()
        else:
            event.ignore()
