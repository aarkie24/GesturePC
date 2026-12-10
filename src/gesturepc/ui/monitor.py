"""Camera preview and hand landmarks for the Live Monitor."""

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QCloseEvent, QImage, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QCheckBox, QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from gesturepc.camera.pipeline import CameraPipeline, HandLandmarks, PreviewFrame


HAND_CHAINS = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12), (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (0, 17))


class CameraPreview(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(380, 260)
        self.setAccessibleName("Camera preview and hand landmarks")
        self._image = QImage()
        self._hands: tuple[HandLandmarks, ...] = ()

    def show_frame(self, preview: PreviewFrame | None) -> None:
        self._image = QImage()
        self._hands = ()
        if preview is not None and preview.captured.bgr is not None:
            frame = preview.captured.bgr
            height, width = frame.shape[:2]
            self._image = QImage(frame.data, width, height, frame.strides[0], QImage.Format.Format_BGR888).copy()
            self._hands = preview.hands
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#0a0f1a"))
        if self._image.isNull():
            painter.setPen(QColor("#aab8cd"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Camera preview")
            return

        size = self._image.size().scaled(QSize(self.width(), self.height()), Qt.AspectRatioMode.KeepAspectRatio)
        target = QRectF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2, size.width(), size.height())
        painter.drawImage(target, self._image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for hand in self._hands:
            color = QColor("#5eead4" if hand.side == "Left" else "#c4b5fd")
            points = [QPointF(target.x() + x * target.width(), target.y() + y * target.height()) for x, y, _ in hand.image_points]
            if len(points) != 21:
                continue
            painter.setPen(QPen(color, 2))
            for chain in HAND_CHAINS:
                for start, end in zip(chain, chain[1:]):
                    painter.drawLine(points[start], points[end])
            painter.setBrush(color)
            for point in points:
                painter.drawEllipse(point, 2.5, 2.5)


class LiveMonitor(QWidget):
    preview_received = Signal(object)
    camera_activity_changed = Signal(bool)

    def __init__(self, make_pipeline: Callable[[], CameraPipeline]) -> None:
        super().__init__()
        self._make_pipeline = make_pipeline
        self._pipeline: CameraPipeline | None = None
        self._timer = QTimer(self, interval=33)
        self._timer.timeout.connect(self._poll_camera)

        self.preview = CameraPreview()
        self.camera_status = QLabel("Camera off")
        self.camera_status.setWordWrap(True)
        self.hands_status = QLabel("—")
        self.latency_status = QLabel("—")
        self.automation_status = QLabel("Live off")
        self.automation_status.setWordWrap(True)
        self.live_button = QPushButton("Enable Live")
        self.live_button.hide()
        self.cursor_toggle = QComboBox()
        self.cursor_click = QComboBox()
        self.cursor_smoothing = QCheckBox("Smooth cursor")
        self.cursor_status = QLabel("Cursor off")
        self.cursor_controls = QWidget()
        cursor_layout = QFormLayout(self.cursor_controls)
        cursor_layout.setContentsMargins(0, 0, 0, 0)
        cursor_layout.addRow("Toggle pose", self.cursor_toggle)
        cursor_layout.addRow("Click pose", self.cursor_click)
        cursor_layout.addRow(self.cursor_smoothing)
        cursor_layout.addRow(self.cursor_status)
        self.cursor_controls.hide()
        self.camera_button = QPushButton("Start Camera")
        self.camera_button.clicked.connect(self._toggle_camera)

        title = QLabel("Live Monitor")
        title.setObjectName("viewTitle")
        side = QFrame()
        side.setObjectName("monitorPanel")
        sidebar = QVBoxLayout(side)
        sidebar.setContentsMargins(16, 16, 16, 16)
        for label, value in (
            ("Camera", self.camera_status), ("Hands detected", self.hands_status),
            ("Tracking latency", self.latency_status), ("Automation", self.automation_status),
        ):
            heading = QLabel(label)
            heading.setObjectName("fieldName")
            sidebar.addWidget(heading)
            sidebar.addWidget(value)
            sidebar.addSpacing(10)
        sidebar.addStretch()
        sidebar.addWidget(self.cursor_controls)
        sidebar.addWidget(self.live_button)
        sidebar.addWidget(self.camera_button)

        content = QHBoxLayout()
        content.setSpacing(16)
        content.addWidget(self.preview, 1)
        side.setMinimumWidth(185)
        side.setMaximumWidth(235)
        content.addWidget(side)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 20)
        layout.setSpacing(14)
        layout.addWidget(title)
        layout.addLayout(content, 1)

    @Slot()
    def _toggle_camera(self) -> None:
        if self._pipeline is not None:
            self.stop_camera()
            return
        try:
            pipeline = self._make_pipeline()
            pipeline.__enter__()
        except (OSError, RuntimeError, ValueError) as error:
            self._set_status(f"Camera error: {error}")
            return
        self._pipeline = pipeline
        self.camera_button.setText("Stop Camera")
        self._set_status("Starting camera…")
        self._timer.start()
        self.camera_activity_changed.emit(True)

    def stop_camera(self) -> bool:
        self._timer.stop()
        if self._pipeline is not None:
            try:
                self._pipeline.close()
            except RuntimeError as error:
                self._set_status(str(error))
                return False
        self._pipeline = None
        self.camera_button.setText("Start Camera")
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
        self.preview.show_frame(preview)
        self.camera_status.setText("Camera running")
        self.hands_status.setText(", ".join(sorted(hand.side for hand in preview.hands)) or "None")
        self.latency_status.setText(f"{preview.latency_ns / 1_000_000:.1f} ms")

    def _set_status(self, status: str) -> None:
        self.preview.show_frame(None)
        self.camera_status.setText(status)
        self.hands_status.setText("—")
        self.latency_status.setText("—")

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.stop_camera():
            event.accept()
        else:
            event.ignore()
