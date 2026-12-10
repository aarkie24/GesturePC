"""OpenCV camera and MediaPipe adapters owned by their respective workers."""

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Literal

import cv2
import mediapipe as mp

from gesturepc.camera.model import create_landmarker
from gesturepc.camera.pipeline import CameraPipeline, FrameImage, HandLandmarks, Point


class OpenCVCamera:
    def __init__(self, index: int) -> None:
        self._index = index
        self._capture: cv2.VideoCapture | None = None

    def read(self) -> FrameImage | None:
        if self._capture is None:
            self._capture = cv2.VideoCapture(self._index)
            if not self._capture.isOpened():
                self.close()
                return None

        ok, frame = self._capture.read()
        if not ok or frame is None:
            self.close()
            return None
        return frame

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None


class MediaPipeTracker:
    def __init__(self, tracker: mp.tasks.vision.HandLandmarker) -> None:
        self._tracker = tracker

    def detect(self, frame: FrameImage, timestamp_ms: int) -> tuple[HandLandmarks, ...]:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._tracker.detect_for_video(image, timestamp_ms)
        hands = []
        for categories, landmarks, world in zip(result.handedness, result.hand_landmarks, result.hand_world_landmarks):
            if not categories or len(landmarks) != 21 or len(world) != 21:
                continue
            category = categories[0]
            if category.category_name not in ("Left", "Right"):
                continue
            side: Literal["Left", "Right"] = "Left" if category.category_name == "Left" else "Right"
            image_points: tuple[Point, ...] = tuple((point.x, point.y, point.z) for point in landmarks)
            world_points: tuple[Point, ...] = tuple((point.x, point.y, point.z) for point in world)
            hands.append(HandLandmarks(side, category.score, image_points, world_points))
        return tuple(hands)


@contextmanager
def open_mediapipe_tracker(model_path: Path) -> Iterator[MediaPipeTracker]:
    with create_landmarker(model_path) as tracker:
        yield MediaPipeTracker(tracker)


def create_pipeline(model_path: Path, camera_index: int) -> CameraPipeline:
    return CameraPipeline(lambda: OpenCVCamera(camera_index), lambda: open_mediapipe_tracker(model_path))
