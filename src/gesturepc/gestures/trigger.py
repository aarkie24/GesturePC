"""Emit a discrete trigger after a stable, held pose."""

from collections.abc import Callable
from time import monotonic_ns


TriggerKey = tuple[int, ...]
DEFAULT_HOLD_NS = 1_000_000_000


class HoldTrigger:
    def __init__(self, hold_ns: int = DEFAULT_HOLD_NS, clock_ns: Callable[[], int] = monotonic_ns) -> None:
        if hold_ns <= 0:
            raise ValueError("Hold duration must be positive")
        self._hold_ns = hold_ns
        self._clock_ns = clock_ns
        self.reset()

    def reset(self) -> None:
        self._candidate: TriggerKey | None = None
        self._started = 0
        self._fired = False

    def update(self, candidate: TriggerKey | None) -> TriggerKey | None:
        if candidate is None:
            self.reset()
            return None
        now = self._clock_ns()
        if candidate != self._candidate:
            self._candidate = candidate
            self._started = now
            self._fired = False
            return None
        if self._fired or (now - self._started) < self._hold_ns:
            return None
        self._fired = True
        return candidate
