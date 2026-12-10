from concurrent.futures import ThreadPoolExecutor
from threading import Event

from gesturepc.workflows.actions import Action, ActionKind, Workflow
from gesturepc.workflows.runner import RunStatus, WorkflowRunner


LEFT = Action(ActionKind.SNAP_LEFT)
RIGHT = Action(ActionKind.SNAP_RIGHT)
MEDIA = Action(ActionKind.MEDIA_PLAY_PAUSE)


def test_dispatches_in_order_and_reports_success():
    dispatched = []
    with WorkflowRunner(dispatched.append) as runner:
        future = runner.start(Workflow(1, "Arrange", (LEFT, RIGHT)))
        assert future is not None
        assert future.result(timeout=2).status == RunStatus.SUCCEEDED
    assert dispatched == [LEFT, RIGHT]


def test_first_failure_prevents_later_actions_and_reports_failed_step():
    dispatched = []

    def dispatch(action):
        dispatched.append(action)
        if action == RIGHT:
            raise RuntimeError("fake desktop error")

    with WorkflowRunner(dispatch) as runner:
        future = runner.start(Workflow(1, "Arrange", (LEFT, RIGHT, MEDIA)))
        assert future is not None
        result = future.result(timeout=2)
    assert result.status == RunStatus.FAILED
    assert result.failed_step == 2
    assert result.message == "Workflow failed"
    assert dispatched == [LEFT, RIGHT]


def test_overlapping_requests_are_dropped_and_cancellation_blocks_remaining_steps():
    entered, release = Event(), Event()
    dispatched = []

    def dispatch(action):
        dispatched.append(action)
        if action == LEFT:
            entered.set()
            assert release.wait(timeout=5)

    with WorkflowRunner(dispatch) as runner:
        first = runner.start(Workflow(1, "Arrange", (LEFT, RIGHT)))
        assert first is not None
        assert entered.wait(timeout=2)
        try:
            fresh = Workflow(2, "Media", (MEDIA,))
            with ThreadPoolExecutor(max_workers=4) as callers:
                assert list(callers.map(runner.start, [fresh] * 4)) == [None] * 4
            runner.cancel_active()
        finally:
            release.set()
        assert first.result(timeout=2).status == RunStatus.CANCELLED
        second = runner.start(fresh)
        assert second is not None
        assert second.result(timeout=2).status == RunStatus.SUCCEEDED
    assert dispatched == [LEFT, MEDIA]
    assert runner.start(fresh) is None
