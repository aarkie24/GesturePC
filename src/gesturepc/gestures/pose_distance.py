"""Compare fingertip spacing and individual finger bends in palm units."""

from collections.abc import Iterable
from dataclasses import dataclass
from statistics import median

import numpy as np

from gesturepc.gestures.features import FINGER_JOINTS, Feature, unit_vector


# Compare every unordered fingertip pair, with a band between clear proximity and separation.
TIP_INDICES = (4, 8, 12, 16, 20)
TIP_PAIRS = np.triu_indices(len(TIP_INDICES), k=1)
CONTACT_MAX = 0.22
SEPARATED_MIN = 0.42


@dataclass(frozen=True)
class PoseComparison:
    score: float
    spacing_conflict: bool = False


@dataclass(frozen=True, eq=False)
class PoseGeometry:
    shape: Feature
    bends: Feature | None
    fingertip_gaps: Feature | None

    @classmethod
    def from_feature(cls, feature: Feature) -> "PoseGeometry":
        if feature.shape not in ((63,), (130,)):
            raise ValueError("Pose features must represent one or two hands")
        shape = unit_vector(feature)
        hand_values = 126 if shape.size == 130 else 63
        points = shape[:hand_values].reshape(-1, 21, 3)
        palm_size = np.linalg.norm(points[:, 9] - points[:, 0], axis=1)
        bones = np.diff(points[:, FINGER_JOINTS], axis=2)
        lengths = np.linalg.norm(bones, axis=-1, keepdims=True)
        if np.any(palm_size <= 1e-8) or np.any(lengths <= 1e-8):
            return cls(shape, None, None)
        directions = bones / lengths
        dots = (directions[:, :, :-1] * directions[:, :, 1:]).sum(axis=-1)
        bends = np.arccos(np.clip(dots, -1.0, 1.0)) / np.pi
        tips = points[:, TIP_INDICES]
        gaps = np.linalg.norm(tips[:, TIP_PAIRS[0]] - tips[:, TIP_PAIRS[1]], axis=-1) / palm_size[:, None]
        return cls(shape, bends, gaps)

    def conflicts_with(self, other: "PoseGeometry") -> bool:
        if self.fingertip_gaps is None or other.fingertip_gaps is None:
            return False
        first, second = self.fingertip_gaps, other.fingertip_gaps
        return bool(np.any((np.minimum(first, second) <= CONTACT_MAX) & (np.maximum(first, second) >= SEPARATED_MIN)))

    def compare(self, other: "PoseGeometry") -> PoseComparison:
        position_error = float(np.clip(1 - np.dot(self.shape, other.shape), 0.0, 1.0))
        if self.bends is None or other.bends is None or self.fingertip_gaps is None or other.fingertip_gaps is None:
            return PoseComparison(1 - position_error)

        # A changed finger must count even when the other four fingers agree.
        bend_errors = np.abs(self.bends - other.bends)
        bend_error = float(0.45 * bend_errors.mean() + 0.55 * bend_errors.max())
        gap_errors = np.clip(np.abs(self.fingertip_gaps - other.fingertip_gaps), 0.0, 1.0)
        gap_error = float(0.60 * gap_errors.max() + 0.40 * gap_errors.mean())
        distance = max(position_error, 0.25 * position_error + 0.40 * bend_error + 0.35 * gap_error)
        return PoseComparison(1 - distance, self.conflicts_with(other))


def fingertip_spacing_varies(poses: Iterable[PoseGeometry]) -> bool:
    gaps = [pose.fingertip_gaps for pose in poses if pose.fingertip_gaps is not None]
    if len(gaps) < 2:
        return False
    gap_matrix = np.stack(gaps)
    return bool(np.any((gap_matrix.min(axis=0) <= CONTACT_MAX) & (gap_matrix.max(axis=0) >= SEPARATED_MIN)))


def template_comparison(pose: PoseGeometry, samples: tuple[PoseGeometry, ...]) -> PoseComparison:
    comparisons = [pose.compare(sample) for sample in samples]
    matching = [result.score for result in comparisons if not result.spacing_conflict]
    if len(matching) < 2:
        return PoseComparison(median(result.score for result in comparisons), spacing_conflict=True)
    # A candidate must be close to at least two of the three independently recorded holds.
    return PoseComparison(sorted(matching, reverse=True)[1])
