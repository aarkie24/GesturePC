"""Choose a single eligible trigger before measuring its stability."""

from collections.abc import Callable

from gesturepc.gestures.features import PoseMode
from gesturepc.gestures.matcher import PoseMatch
from gesturepc.gestures.trigger import TriggerKey


def choose_trigger(matches: tuple[PoseMatch, ...], has_binding: Callable[[TriggerKey], bool]) -> TriggerKey | None:
    accepted = {match.gesture.mode: match.gesture.id for match in matches if match.rejection is None}
    both = accepted.get(PoseMode.BOTH)
    singles = tuple(sorted(accepted[mode] for mode in (PoseMode.LEFT, PoseMode.RIGHT) if mode in accepted))
    combined = (both,) if both is not None and has_binding((both,)) else None
    if len(singles) == 2:
        pair = singles if has_binding(singles) else None
        return None if combined is not None and pair is not None else combined or pair
    if combined is not None:
        return combined
    return singles if singles and has_binding(singles) else None
