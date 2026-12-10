"""Deterministic, handed static features from camera landmark observations."""

from enum import StrEnum

import numpy as np
from numpy.typing import NDArray

from gesturepc.camera.pipeline import HandLandmarks


class PoseMode(StrEnum):
    LEFT = "Left hand"
    RIGHT = "Right hand"
    BOTH = "Both hands"

    @property
    def feature_size(self) -> int:
        return 130 if self is PoseMode.BOTH else 63


Feature = NDArray[np.float64]


def unit_vector(vector: Feature) -> Feature:
    norm = float(np.linalg.norm(vector))
    if not np.isfinite(norm) or norm <= 1e-8:
        raise ValueError("Pose contains invalid or degenerate landmarks")
    return vector / norm


def extract_pose(hands: tuple[HandLandmarks, ...], mode: PoseMode, width: int, height: int) -> Feature:
    if width <= 0 or height <= 0:
        raise ValueError("Camera frame dimensions must be positive")
    sides = ("Left", "Right") if mode is PoseMode.BOTH else ("Left" if mode is PoseMode.LEFT else "Right",)
    shapes, wrists, scales = [], [], []
    for side in sides:
        matches = [hand for hand in hands if hand.side == side]
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one {side.lower()} hand")
        points = np.asarray(matches[0].image_points, dtype=np.float64)
        if points.shape != (21, 3) or not np.all(np.isfinite(points)):
            raise ValueError("Expected 21 finite landmarks per hand")
        points = points * (width / height, 1, width / height)
        wrist = points[0]
        centered = points - wrist
        scale = float(np.linalg.norm(centered[9]))
        if not np.isfinite(scale) or scale <= 1e-8:
            raise ValueError("Hand span is too small to normalize")
        wrists.append(wrist)
        scales.append(scale)
        shapes.append(centered.ravel() / scale)

    if mode is PoseMode.BOTH:
        common_scale = (scales[0] + scales[1]) / 2
        # Image-model depth is wrist-relative. Preserve wrist separation in X/Y and relative apparent hand size.
        relative = (wrists[1][:2] - wrists[0][:2]) / common_scale
        shapes.append(np.array((*relative, scales[0] / common_scale, scales[1] / common_scale)))
    return unit_vector(np.concatenate(shapes))


def similarity(first: Feature, second: Feature) -> float:
    return float(np.clip(np.dot(unit_vector(first), unit_vector(second)), -1.0, 1.0))
