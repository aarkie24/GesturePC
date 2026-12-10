"""Bounded capture-to-tracking pipeline with injectable camera and clock."""

from dataclasses import dataclass
from queue import Empty, SimpleQueue
from threading import Condition, Event, Thread
from time import monotonic, monotonic_ns
from typing import Callable, ContextManager, Generic, Literal, Protocol, TypeVar

from numpy import uint8
from numpy.typing import NDArray


FrameImage = NDArray[uint8]
HandSide = Literal["Left", "Right"]
Point = tuple[float, float, float]
T = TypeVar("T")


@dataclass(frozen=True)
class HandLandmarks:
    side: HandSide
    confidence: float
    image_points: tuple[Point, ...]
    world_points: tuple[Point, ...]


@dataclass(frozen=True)
class CapturedFrame:
    timestamp_ns: int
    bgr: FrameImage | None


@dataclass(frozen=True)
class PreviewFrame:
    captured: CapturedFrame
    hands: tuple[HandLandmarks, ...]
    latency_ns: int


class CameraSource(Protocol):
    def read(self) -> FrameImage | None: ...

    def close(self) -> None: ...


class Tracker(Protocol):
    def detect(self, frame: FrameImage, timestamp_ms: int) -> tuple[HandLandmarks, ...]: ...


class LatestSlot(Generic[T]):
    """Single-consumer slot that replaces unread data and wakes on closure."""

    def __init__(self) -> None:
        self._condition = Condition()
        self._item: T | None = None
        self._closed = False

    def publish(self, item: T) -> None:
        with self._condition:
            if not self._closed:
                self._item = item
                self._condition.notify()

    def take(self, timeout: float | None = None) -> T | None:
        with self._condition:
            self._condition.wait_for(lambda: self._item is not None or self._closed, timeout)
            item, self._item = self._item, None
            return item

    def close(self) -> None:
        with self._condition:
            self._closed = True
            self._item = None
            self._condition.notify_all()


class CameraPipeline:
    """Single-session pipeline; a new instance owns each camera session."""

    def __init__(
        self,
        open_camera: Callable[[], CameraSource],
        open_tracker: Callable[[], ContextManager[Tracker]],
        clock_ns: Callable[[], int] = monotonic_ns,
    ) -> None:
        self._open_camera = open_camera
        self._open_tracker = open_tracker
        self._clock_ns = clock_ns
        self._stop = Event()
        self._frames = LatestSlot[CapturedFrame]()
        self._previews = LatestSlot[PreviewFrame]()
        self._failures = SimpleQueue[Exception]()
        self._capture = Thread(target=self._run_capture, name="gesturepc-capture", daemon=True)
        self._tracking = Thread(target=self._run_tracking, name="gesturepc-tracking", daemon=True)

    def __enter__(self) -> "CameraPipeline":
        self._tracking.start()
        self._capture.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def next_preview(self, timeout: float | None = None) -> PreviewFrame | None:
        preview = self._previews.take(timeout)
        try:
            failure = self._failures.get_nowait()
        except Empty:
            return preview
        raise RuntimeError(f"Camera pipeline stopped: {failure}") from failure

    def close(self, timeout: float = 2.0) -> None:
        self._stop.set()
        self._frames.close()
        self._previews.close()
        deadline = monotonic() + timeout
        for worker in (self._capture, self._tracking):
            if worker.ident is not None:
                worker.join(max(0.0, deadline - monotonic()))
        if self._capture.is_alive() or self._tracking.is_alive():
            raise RuntimeError("Camera or tracker did not stop within the shutdown timeout")

    def _record_failure(self, error: Exception) -> None:
        self._failures.put(error)
        self._stop.set()
        self._frames.close()
        self._previews.close()

    def _run_capture(self) -> None:
        try:
            source = self._open_camera()
            try:
                while not self._stop.is_set():
                    image = source.read()
                    self._frames.publish(CapturedFrame(self._clock_ns(), image))
                    if image is None:
                        self._stop.wait(0.20)
            finally:
                source.close()
        except Exception as error:
            self._record_failure(error)
        finally:
            self._frames.close()

    def _run_tracking(self) -> None:
        try:
            last_ms = -1
            with self._open_tracker() as tracker:
                while not self._stop.is_set():
                    frame = self._frames.take()
                    if frame is None:
                        break
                    hands: tuple[HandLandmarks, ...] = ()
                    if frame.bgr is not None:
                        last_ms = max(last_ms + 1, frame.timestamp_ns // 1_000_000)
                        hands = tracker.detect(frame.bgr, last_ms)
                    self._previews.publish(PreviewFrame(frame, hands, self._clock_ns() - frame.timestamp_ns))
        except Exception as error:
            self._record_failure(error)
        finally:
            self._previews.close()
