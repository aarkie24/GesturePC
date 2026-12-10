from collections import deque

import numpy as np
import pytest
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


def test_monitor_shows_fake_preview_and_closes_pipeline(qt_app):
    points = tuple((0.4 + index * 0.01, 0.5, 0.0) for index in range(21))
    hand = HandLandmarks("Left", 0.9, points, points)
    pixels = np.zeros((120, 160, 3), dtype=np.uint8)
    pipeline = FakePipeline([PreviewFrame(CapturedFrame(10, pixels), (hand,), 3_500_000)])
    monitor = LiveMonitor(lambda: pipeline)
    monitor.resize(800, 500)
    monitor.show()
    qt_app.processEvents()

    assert not pipeline.opened
    monitor.camera_button.click()
    monitor._poll_camera()
    qt_app.processEvents()

    assert pipeline.opened
    assert monitor.camera_status.text() == "Camera running"
    assert monitor.hands_status.text() == "Left"
    assert monitor.latency_status.text() == "3.5 ms"
    preview = monitor.preview.grab().toImage()
    center = preview.pixelColor(preview.width() // 2, preview.height() // 2)
    assert center.green() > 100

    assert monitor.close()
    assert pipeline.closed


def test_monitor_surfaces_camera_loss_and_worker_error(qt_app):
    pipeline = FakePipeline([PreviewFrame(CapturedFrame(10, None), (), 0), RuntimeError("camera failed")])
    monitor = LiveMonitor(lambda: pipeline)
    monitor.camera_button.click()
    monitor._poll_camera()
    assert "unavailable" in monitor.camera_status.text()

    monitor._poll_camera()
    assert monitor.camera_status.text() == "camera failed"
    assert monitor.camera_button.text() == "Start Camera"
    assert pipeline.closed


def test_default_launch_opens_desktop(monkeypatch):
    calls = []
    monkeypatch.setattr(desktop, "run_desktop", lambda model, index: calls.append((model, index)) or 0)
    assert main([]) == 0
    assert len(calls) == 1
    assert calls[0][0].name == "hand_landmarker.task"
    assert calls[0][1] == 0
