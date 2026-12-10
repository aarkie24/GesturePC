"""Validate and average three independent bursts for one saved pose."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from gesturepc.gestures.features import Feature, PoseMode, similarity, unit_vector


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
    if min_samples < 1:
        raise ValueError("At least one sample is required per burst")

    averages = []
    for burst in bursts:
        valid = [unit_vector(sample) for sample in burst if _usable(sample, mode.feature_size)]
        if len(valid) < min_samples:
            raise ValueError("A burst has too few valid frames")
        averages.append(unit_vector(np.mean(valid, axis=0)))

    for first, second in combinations(averages, 2):
        if similarity(first, second) < REGISTRATION_CUTOFF - 1e-12:
            raise ValueError("The three holds must each match at least 95% pairwise")
    return averages[0], averages[1], averages[2]


def _usable(vector: Feature, length: int) -> bool:
    return vector.shape == (length,) and bool(np.all(np.isfinite(vector))) and np.linalg.norm(vector) > 1e-8
