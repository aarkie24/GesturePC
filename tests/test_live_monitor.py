from collections import deque

import numpy as np
import pytest
from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from gesturepc.app import main
from gesturepc.camera.pipeline import CapturedFrame, HandLandmarks, PreviewFrame
from gesturepc.ui import desktop
from gesturepc.ui.monitor import LiveMonitor


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication(["gesturepc-test", "-platform", "offscreen"])


class FakePipeline:
    def __init__(self, previews):
        self.previews = deque(previews)
        self.opened = False
        self.closed = False

    def __enter__(self):
        self.opened = True
        return self

    def next_preview(self, timeout):
        if not self.previews:
            return None
        item = self.previews.popleft()
        if isinstance(item, Exception):
            raise item
        return item

    def close(self):
        self.closed = True


def click_control(monitor, name):
    widget = monitor.quick
    control = widget.rootObject().findChild(QQuickItem, name)
    center = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=center)


def test_monitor_shows_fake_preview_and_closes_pipeline(qt_app):
    points = tuple((0.4 + index * 0.01, 0.5, 0.0) for index in range(21))
    hand = HandLandmarks("Left", 0.9, points, points)
    pixels = np.zeros((120, 160, 3), dtype=np.uint8)
    pipeline = FakePipeline([PreviewFrame(CapturedFrame(10, pixels), (hand,), 3_500_000)])
    monitor = LiveMonitor(lambda: pipeline)
    monitor.resize(800, 500)
    monitor.show()
    qt_app.processEvents()
    assert monitor.quick.grabFramebuffer().pixelColor(5, 5).name() == "#101114"

    assert not pipeline.opened
    click_control(monitor, "cameraControl")
    monitor._poll_camera()
    qt_app.processEvents()

    assert pipeline.opened
    assert monitor.presentation.state["cameraStatus"] == "Camera running"
    assert monitor.presentation.state["hands"] == "1 hand tracked"
    assert monitor.presentation.state["latency"] == "3.5 ms"
    camera = monitor.quick.rootObject().findChild(QQuickItem, "cameraImage")
    assert camera.property("sourceSize") == QSize(160, 120)
    video_center = camera.mapToScene(QPointF(camera.width() / 2, camera.height() / 2))
    rendered = monitor.quick.grabFramebuffer()
    assert rendered.pixelColor((video_center * rendered.devicePixelRatio()).toPoint()).green() > 100
    preview = monitor._frames.requestImage("live", QSize(), QSize())
    center = preview.pixelColor(preview.width() // 2, preview.height() // 2)
    assert center.green() > 100
    click_control(monitor, "landmarksControl")
    assert not monitor.presentation.state["landmarks"]
    preview = monitor._frames.requestImage("live", QSize(), QSize())
    assert preview.pixelColor(80, 60).green() == 0

    assert monitor.close()
    assert pipeline.closed


def test_monitor_surfaces_camera_loss_and_worker_error(qt_app):
    pipeline = FakePipeline([PreviewFrame(CapturedFrame(10, None), (), 0), RuntimeError("camera failed")])
    monitor = LiveMonitor(lambda: pipeline)
    monitor.presentation.toggleCamera()
    monitor._poll_camera()
    assert "unavailable" in monitor.presentation.state["cameraStatus"]

    monitor._poll_camera()
    assert monitor.presentation.state["cameraStatus"] == "camera failed"
    assert not monitor.camera_active
    assert pipeline.closed


def test_default_launch_opens_desktop(monkeypatch):
    calls = []
    monkeypatch.setattr(desktop, "run_desktop", lambda model, index: calls.append((model, index)) or 0)
    assert main([]) == 0
    assert len(calls) == 1
    assert calls[0][0].name == "hand_landmarker.task"
    assert calls[0][1] == 0
