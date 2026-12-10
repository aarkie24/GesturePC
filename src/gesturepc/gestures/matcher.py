"""Shared static pose matching with unknown and ambiguity rejection."""

from collections.abc import Iterable
from dataclasses import dataclass

from gesturepc.camera.pipeline import HandLandmarks
from gesturepc.gestures.features import PoseMode, extract_pose
from gesturepc.gestures.pose_distance import PoseGeometry, template_comparison
from gesturepc.gestures.registration import GestureTemplate


@dataclass(frozen=True)
class PoseMatch:
    gesture: GestureTemplate
    score: float
    rejection: str | None = None


class StaticMatcher:
    def __init__(self, *, cutoff: float = 0.92, margin: float = 0.03) -> None:
        self._cutoff = cutoff
        self._margin = margin
        self._cached_templates: tuple[GestureTemplate, ...] = ()
        self._geometry_by_mode: dict[PoseMode, list[tuple[GestureTemplate, tuple[PoseGeometry, ...]]]] = {}

    def recognize(
        self,
        hands: tuple[HandLandmarks, ...],
        width: int,
        height: int,
        templates: Iterable[GestureTemplate],
        *,
        include_alternatives: bool = False,
    ) -> tuple[PoseMatch, ...]:
        candidates = tuple(templates)
        if candidates != self._cached_templates:
            self._geometry_by_mode = {mode: [] for mode in PoseMode}
            for gesture in candidates:
                geometry = tuple(PoseGeometry.from_feature(sample) for sample in gesture.samples)
                self._geometry_by_mode[gesture.mode].append((gesture, geometry))
            self._cached_templates = candidates
        results = []
        for mode in PoseMode:
            compatible = self._geometry_by_mode.get(mode, ())
            if not compatible:
                continue
            try:
                geometry = PoseGeometry.from_feature(extract_pose(hands, mode, width, height))
            except ValueError:
                continue
            if geometry.bends is None:
                continue
            scores = []
            rejected = []
            for gesture, samples in compatible:
                comparison = template_comparison(geometry, samples)
                if comparison.spacing_conflict:
                    rejected.append(PoseMatch(gesture, comparison.score, "Fingertip spacing differs"))
                else:
                    scores.append(PoseMatch(gesture, comparison.score))
            if not scores:
                if include_alternatives:
                    results.extend(sorted(rejected, key=lambda match: (-match.score, match.gesture.id)))
                else:
                    results.append(max(rejected, key=lambda match: (match.score, -match.gesture.id)))
                continue
            scores.sort(key=lambda match: (-match.score, match.gesture.id))
            best = scores[0]
            if best.score < self._cutoff:
                best = PoseMatch(best.gesture, best.score, "Below match threshold")
            elif len(scores) > 1 and best.score - scores[1].score < self._margin:
                best = PoseMatch(best.gesture, best.score, "Ambiguous match")
            results.append(best)
            if include_alternatives:
                for alternative in scores[1:]:
                    if alternative.score < self._cutoff:
                        reason = "Below match threshold"
                    elif best.rejection == "Ambiguous match" and best.score - alternative.score < self._margin:
                        reason = "Ambiguous alternative"
                    else:
                        reason = "Lower similarity"
                    results.append(PoseMatch(alternative.gesture, alternative.score, reason))
                results.extend(rejected)
        return tuple(results)
