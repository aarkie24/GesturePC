from contextlib import nullcontext
from queue import Empty, Queue
from threading import Event

import numpy as np
import pytest

from gesturepc.camera import backends
from gesturepc.camera.pipeline import CameraPipeline, HandLandmarks, LatestSlot


class FakeCamera:
    def __init__(self):
        self.frames = Queue()
        self.closed = Event()

    def read(self):
        try:
            return self.frames.get(timeout=0.5)
        except Empty:
            return None

    def close(self):
        self.closed.set()


class FakeTracker:
    def __init__(self):
        self.timestamps = []

    def detect(self, frame, timestamp_ms):
        self.timestamps.append(timestamp_ms)
        return (HandLandmarks("Left", 1.0, (), ()), HandLandmarks("Right", 1.0, (), ()))


def test_latest_slot_replaces_unread_frame_and_clears_on_close():
    slot = LatestSlot[int]()
    slot.publish(1)
    slot.publish(2)
    assert slot.take(timeout=0) == 2
    assert slot.take(timeout=0) is None
    slot.publish(3)
    slot.close()
    slot.publish(4)
    assert slot.take() is None


def test_pipeline_reports_two_hands_loss_recovery_and_stops():
    camera = FakeCamera()
    tracker = FakeTracker()
    pixels = np.zeros((2, 2, 3), dtype=np.uint8)

    with CameraPipeline(lambda: camera, lambda: nullcontext(tracker), clock_ns=lambda: 5_000_000) as pipeline:
        camera.frames.put(pixels)
        first = pipeline.next_preview(timeout=2)
        assert first is not None
        assert first.captured.timestamp_ns == 5_000_000
        assert first.latency_ns == 0
        assert [hand.side for hand in first.hands] == ["Left", "Right"]

        camera.frames.put(None)
        loss = pipeline.next_preview(timeout=2)
        assert loss is not None
        assert loss.captured.bgr is None
        assert loss.hands == ()

        camera.frames.put(pixels)
        recovered = pipeline.next_preview(timeout=2)
        assert recovered is not None
        assert recovered.hands == first.hands

    assert camera.closed.is_set()
    assert tracker.timestamps == [5, 6]
    assert pipeline.next_preview(timeout=0) is None


def test_pipeline_surfaces_capture_failure_and_closes():
    def fail_open():
        raise OSError("driver failed")

    with CameraPipeline(fail_open, lambda: nullcontext(FakeTracker())) as pipeline:
        with pytest.raises(RuntimeError, match="driver failed"):
            pipeline.next_preview(timeout=2)


def test_opencv_reopens_after_read_failure(monkeypatch):
    pixels = np.zeros((2, 2, 3), dtype=np.uint8)

    class FakeHandle:
        def __init__(self, ok):
            self.ok = ok
            self.released = False

        def isOpened(self):
            return True

        def read(self):
            return (self.ok, pixels if self.ok else None)

        def release(self):
            self.released = True

    failed, recovered = FakeHandle(False), FakeHandle(True)
    handles = iter((failed, recovered))
    monkeypatch.setattr(backends.cv2, "VideoCapture", lambda index: next(handles))
    camera = backends.OpenCVCamera(0)
    assert camera.read() is None
    assert failed.released
    assert camera.read() is pixels
    camera.close()
    assert recovered.released
