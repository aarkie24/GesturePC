"""Shared static pose matching with unknown and ambiguity rejection."""

from collections.abc import Iterable
from dataclasses import dataclass

from gesturepc.camera.pipeline import HandLandmarks
from gesturepc.gestures.features import PoseMode, extract_pose, similarity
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

    def recognize(
        self,
        hands: tuple[HandLandmarks, ...],
        width: int,
        height: int,
        templates: Iterable[GestureTemplate],
    ) -> tuple[PoseMatch, ...]:
        candidates = tuple(templates)
        results = []
        for mode in PoseMode:
            compatible = [gesture for gesture in candidates if gesture.mode is mode]
            if not compatible:
                continue
            try:
                feature = extract_pose(hands, mode, width, height)
            except ValueError:
                continue
            scores = sorted(
                (PoseMatch(gesture, max(similarity(feature, sample) for sample in gesture.samples)) for gesture in compatible),
                key=lambda match: (-match.score, match.gesture.id),
            )
            best = scores[0]
            if best.score < self._cutoff:
                best = PoseMatch(best.gesture, best.score, "Below match threshold")
            elif len(scores) > 1 and best.score - scores[1].score < self._margin:
                best = PoseMatch(best.gesture, best.score, "Ambiguous match")
            results.append(best)
        return tuple(results)
