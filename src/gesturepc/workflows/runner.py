"""Single-run dispatch with cancellation between desktop actions."""

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from enum import StrEnum
from threading import Event, Lock

from gesturepc.workflows.actions import Action, Workflow


class RunStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class RunResult:
    status: RunStatus
    failed_step: int | None = None

    @property
    def message(self) -> str | None:
        return "Workflow failed" if self.status == RunStatus.FAILED else None


class WorkflowRunner:
    def __init__(self, dispatch: Callable[[Action], None]) -> None:
        self._dispatch = dispatch
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="gesturepc-workflow")
        self._lock = Lock()
        self._active: tuple[Future[RunResult], Event] | None = None
        self._closed = False

    def __enter__(self) -> "WorkflowRunner":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @property
    def busy(self) -> bool:
        with self._lock:
            return self._active is not None and not self._active[0].done()

    def start(self, workflow: Workflow) -> Future[RunResult] | None:
        """Admit one run. Return None when busy or closed, without queuing work."""
        with self._lock:
            if self._closed or (self._active is not None and not self._active[0].done()):
                return None
            cancellation = Event()
            future = self._worker.submit(self._run, workflow, cancellation)
            self._active = future, cancellation
            return future

    def cancel_active(self) -> None:
        with self._lock:
            if self._active is not None:
                self._active[1].set()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            if self._active is not None:
                self._active[1].set()
        self._worker.shutdown(wait=True)

    def _run(self, workflow: Workflow, cancellation: Event) -> RunResult:
        for index, action in enumerate(workflow.actions, start=1):
            if cancellation.is_set():
                return RunResult(RunStatus.CANCELLED)
            try:
                self._dispatch(action)
            except Exception:
                return RunResult(RunStatus.FAILED, failed_step=index)
        status = RunStatus.CANCELLED if cancellation.is_set() else RunStatus.SUCCEEDED
        return RunResult(status)
