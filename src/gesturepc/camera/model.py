"""Versioned hand landmarker configuration and a camera-free smoke check."""

from hashlib import file_digest
from pathlib import Path

import mediapipe as mp
import numpy as np


MODEL_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"


def create_landmarker(model_path: Path) -> mp.tasks.vision.HandLandmarker:
    with model_path.open("rb") as model:
        digest = file_digest(model, "sha256").hexdigest()
    if digest != MODEL_SHA256:
        raise ValueError(f"Unexpected hand landmarker SHA-256 for {model_path}")

    base_options = mp.tasks.BaseOptions(
        model_asset_path=str(model_path.resolve()),
        delegate=mp.tasks.BaseOptions.Delegate.CPU,
    )
    return mp.tasks.vision.HandLandmarker.create_from_options(
        mp.tasks.vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=2,
        )
    )


def check_model(model_path: Path) -> None:
    frame = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.zeros((64, 64, 3), dtype=np.uint8))
    with create_landmarker(model_path) as tracker:
        if tracker.detect_for_video(frame, timestamp_ms=0).hand_landmarks:
            raise RuntimeError("Expected zero hands in the blank smoke-test frame")
