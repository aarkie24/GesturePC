"""Gate manual and live workflow requests and handle emergency cancellation."""

from collections.abc import Callable
from concurrent.futures import Future
from threading import Lock

from gesturepc.workflows.actions import Workflow
from gesturepc.workflows.runner import RunResult, WorkflowRunner


class RuntimeController:
    def __init__(self, runner: WorkflowRunner) -> None:
        self._runner = runner
        self._lock = Lock()
        self._armed = False
        self._stop_available = False

    @property
    def armed(self) -> bool:
        with self._lock:
            return self._armed

    @property
    def stop_available(self) -> bool:
        with self._lock:
            return self._stop_available

    @property
    def busy(self) -> bool:
        return self._runner.busy

    def set_stop_available(self, available: bool) -> None:
        with self._lock:
            self._stop_available = available
            if not available:
                self._armed = False
                self._runner.cancel_active()

    def enable_live(self) -> None:
        with self._lock:
            if not self._stop_available:
                raise RuntimeError("Emergency stop hotkey is unavailable")
            self._armed = True

    def emergency_stop(self) -> None:
        with self._lock:
            self._armed = False
            self._runner.cancel_active()

    def run_manual(self, workflow: Workflow) -> Future[RunResult] | None:
        with self._lock:
            return self._runner.start(workflow) if self._stop_available else None

    def run_live(self, workflow: Workflow) -> Future[RunResult] | None:
        with self._lock:
            return self._runner.start(workflow) if self._armed else None

    def pointer_action(self, dispatch: Callable[[], None]) -> bool:
        with self._lock:
            if not self._armed:
                return False
            dispatch()
            return True
