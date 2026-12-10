"""Gesture-owned pointer control and speed-dependent smoothing."""

from collections.abc import Callable
from dataclasses import dataclass
from math import exp, hypot, isfinite
from time import monotonic_ns
from typing import Protocol

from gesturepc.camera.pipeline import HandLandmarks
from gesturepc.gestures.features import PoseMode
from gesturepc.gestures.matcher import PoseMatch
from gesturepc.gestures.trigger import HoldTrigger


class Pointer(Protocol):
    def move(self, x: float, y: float) -> None: ...

    def click(self) -> None: ...


@dataclass(frozen=True)
class CursorSettings:
    toggle_id: int
    click_id: int | None
    side: PoseMode
    smooth: bool = True

    def __post_init__(self) -> None:
        if self.side not in (PoseMode.LEFT, PoseMode.RIGHT) or self.toggle_id == self.click_id:
            raise ValueError("Cursor controls require distinct single-hand poses from one hand")


class CursorController:
    def __init__(self, pointer: Pointer, dispatch: Callable[[Callable[[], None]], bool], clock_ns: Callable[[], int] = monotonic_ns) -> None:
        self._pointer, self._dispatch, self._clock_ns = pointer, dispatch, clock_ns
        self._toggle = HoldTrigger(clock_ns=clock_ns)
        self.settings: CursorSettings | None = None
        self.reset()

    def configure(self, settings: CursorSettings | None) -> None:
        if settings != self.settings:
            self.settings = settings
            self.reset()

    def reset(self) -> None:
        self.active = False
        self._position: tuple[float, float] | None = None
        self._raw: tuple[float, float] | None = None
        self._last_controls: set[int] = set()
        self._await_release: set[int] = set()
        self.pause()

    def pause(self) -> None:
        self.paused = self.active
        self._sampled_at: int | None = None
        self._await_release.update(self._last_controls)
        self._last_controls.clear()
        self._toggle.reset()

    def update(self, hands: tuple[HandLandmarks, ...], matches: tuple[PoseMatch, ...]) -> tuple[PoseMatch, ...]:
        settings = self.settings
        if settings is None:
            return matches
        side = "Left" if settings.side is PoseMode.LEFT else "Right"
        observed = [hand for hand in hands if hand.side == side and len(hand.image_points) == 21]
        reserved = {settings.toggle_id, settings.click_id}
        accepted = {match.gesture.id for match in matches if match.rejection is None and match.gesture.mode is settings.side}
        previous_controls = self._last_controls
        if len(observed) == 1:
            self._await_release.intersection_update(accepted)
            self._last_controls = {gesture for gesture in accepted if gesture in reserved}
            accepted -= self._await_release
        else:
            self.pause()
        toggled = self._toggle.update((settings.toggle_id,) if len(observed) == 1 and settings.toggle_id in accepted else None)
        if toggled:
            self.active = not self.active
            self.paused = False
            self._position = self._raw = None
            self._sampled_at = None

        if self.active and len(observed) == 1:
            self._move(observed[0], settings.smooth)
            if not self.paused and settings.click_id in accepted and settings.click_id not in previous_controls:
                self._dispatch(self._pointer.click)
        return tuple(
            match for match in matches if match.gesture.id not in reserved
            and (not self.active or match.gesture.mode not in (settings.side, PoseMode.BOTH))
        )

    def _move(self, hand: HandLandmarks, smooth: bool) -> None:
        x, y, _ = hand.image_points[9]
        if not isfinite(x) or not isfinite(y):
            self.pause()
            return
        raw = tuple(min(1.0, max(0.0, (value - 0.15) / 0.70)) for value in (1.0 - x, y))
        now = self._clock_ns()
        point = raw
        if smooth and self._position is not None:
            dt = max(0.001, min(0.10, (now - self._sampled_at) / 1e9)) if self._sampled_at is not None else 0.02
            speed = hypot(raw[0] - self._raw[0], raw[1] - self._raw[1]) / dt if self._raw and not self.paused else 0
            alpha = 1 - exp(-min(65.0, 7.0 + 9.0 * speed) * dt)
            point = tuple(old + alpha * (target - old) for old, target in zip(self._position, raw))
        if self._dispatch(lambda: self._pointer.move(*point)):
            self._sampled_at, self._raw, self._position = now, raw, point
            self.paused = False
