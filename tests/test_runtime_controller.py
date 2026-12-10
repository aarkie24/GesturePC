from threading import Event

import pytest

from gesturepc.runtime.controller import RuntimeController
from gesturepc.workflows.actions import Action, ActionKind, Workflow
from gesturepc.workflows.runner import RunStatus, WorkflowRunner


MEDIA = Action(ActionKind.MEDIA_PLAY_PAUSE)
SNAP = Action(ActionKind.SNAP_LEFT)
WORKFLOW = Workflow(1, "Example", (MEDIA, SNAP))


def test_live_requires_arming_and_manual_works_with_live_off():
    calls = []
    with WorkflowRunner(calls.append) as runner:
        runtime = RuntimeController(runner)
        assert not runtime.armed
        with pytest.raises(RuntimeError, match="hotkey is unavailable"):
            runtime.enable_live()
        assert runtime.run_manual(WORKFLOW) is None
        assert runtime.run_live(WORKFLOW) is None

        runtime.set_stop_available(True)
        manual = runtime.run_manual(WORKFLOW)
        assert manual is not None and manual.result(timeout=2).status == RunStatus.SUCCEEDED
        assert not runtime.armed
        runtime.enable_live()
        live = runtime.run_live(WORKFLOW)
        assert live is not None and live.result(timeout=2).status == RunStatus.SUCCEEDED

    assert calls == [MEDIA, SNAP, MEDIA, SNAP]


@pytest.mark.parametrize("source", ["manual", "live"])
def test_emergency_stop_cancels_either_source_and_disarms(source):
    entered, release = Event(), Event()
    calls = []

    def dispatch(action):
        calls.append(action)
        entered.set()
        assert release.wait(timeout=5)

    with WorkflowRunner(dispatch) as runner:
        runtime = RuntimeController(runner)
        runtime.set_stop_available(True)
        runtime.enable_live()
        future = (runtime.run_manual if source == "manual" else runtime.run_live)(WORKFLOW)
        assert future is not None
        try:
            assert entered.wait(timeout=2)
            runtime.emergency_stop()
            assert not runtime.armed
            assert runtime.run_live(WORKFLOW) is None
        finally:
            release.set()
        assert future.result(timeout=2).status == RunStatus.CANCELLED
        assert calls == [MEDIA]


def test_losing_hotkey_availability_disarms_and_blocks_new_dispatch():
    with WorkflowRunner(lambda action: pytest.fail("Unexpected desktop dispatch")) as runner:
        runtime = RuntimeController(runner)
        runtime.set_stop_available(True)
        runtime.enable_live()
        runtime.set_stop_available(False)
        assert not runtime.armed
        assert runtime.run_manual(WORKFLOW) is None
        assert runtime.run_live(WORKFLOW) is None
