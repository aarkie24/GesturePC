"""Validate and average three independent bursts for one saved pose."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from gesturepc.gestures.features import Feature, PoseMode, similarity, unit_vector
from gesturepc.gestures.pose_distance import PoseGeometry


REGISTRATION_CUTOFF = 0.95


@dataclass(frozen=True, eq=False)
class GestureTemplate:
    id: int
    name: str
    mode: PoseMode
    samples: tuple[Feature, Feature, Feature]


def validate_bursts(
    mode: PoseMode, bursts: Sequence[Sequence[Feature]], *, min_samples: int = 3,
) -> tuple[Feature, Feature, Feature]:
    if len(bursts) != 3:
        raise ValueError("Record three separate holds")
    return validate_averages(mode, [average_burst(mode, burst, min_samples=min_samples) for burst in bursts])


def average_burst(mode: PoseMode, burst: Sequence[Feature], *, min_samples: int = 3) -> Feature:
    if min_samples < 1:
        raise ValueError("At least one sample is required per burst")
    valid = [unit_vector(sample) for sample in burst if _usable(sample, mode.feature_size)]
    if len(valid) < min_samples:
        raise ValueError("A burst has too few valid frames")
    geometry = [PoseGeometry.from_feature(sample) for sample in valid]
    if any(first.conflicts_with(second) for first, second in combinations(geometry, 2)):
        raise ValueError("Thumb and index contact changed during the hold")
    return unit_vector(np.mean(valid, axis=0))


def validate_averages(mode: PoseMode, averages: Sequence[Feature]) -> tuple[Feature, Feature, Feature]:
    if len(averages) != 3:
        raise ValueError("Record three separate holds")
    if not all(_usable(sample, mode.feature_size) for sample in averages):
        raise ValueError("A hold contains invalid landmarks")
    normalized = tuple(unit_vector(sample) for sample in averages)
    geometry = [PoseGeometry.from_feature(sample) for sample in normalized]
    if any(first.conflicts_with(second) for first, second in combinations(geometry, 2)):
        raise ValueError("Thumb and index contact differs between the three holds")
    for first, second in combinations(normalized, 2):
        if similarity(first, second) < REGISTRATION_CUTOFF - 1e-12:
            raise ValueError("The three holds must each match at least 95% pairwise")
    return normalized[0], normalized[1], normalized[2]


def _usable(vector: Feature, length: int) -> bool:
    return vector.shape == (length,) and bool(np.all(np.isfinite(vector))) and np.linalg.norm(vector) > 1e-8
