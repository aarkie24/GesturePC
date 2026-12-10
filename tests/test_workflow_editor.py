from PySide6.QtWidgets import QApplication

from gesturepc.runtime.controller import RuntimeController
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.ui.workflow_editor import WorkflowEditor
from gesturepc.workflows.actions import ActionKind
from gesturepc.workflows.runner import WorkflowRunner


def test_editor_saves_order_and_manual_run_uses_worker_with_live_off(tmp_path):
    app = QApplication.instance() or QApplication(["gesturepc-test", "-platform", "offscreen"])
    store = WorkflowStore(tmp_path / "test.sqlite")
    calls = []

    def fail_on_left(step):
        calls.append(step.kind)
        if step.kind is ActionKind.SNAP_LEFT:
            raise RuntimeError("Fake desktop failure")

    with WorkflowRunner(fail_on_left) as runner:
        runtime = RuntimeController(runner)
        runtime.set_stop_available(True)
        editor = WorkflowEditor(store, runtime)
        editor.name.setText("Arrange")
        for kind in (ActionKind.SNAP_LEFT, ActionKind.MEDIA_PLAY_PAUSE, ActionKind.SNAP_RIGHT):
            editor.action_choice.setCurrentIndex(editor.action_choice.findData(kind.value))
            editor._add_selected()
        editor.actions.setCurrentRow(1)
        editor._move(-1)
        editor.save.click()
        saved = store.list_all()[0]
        assert [step.kind for step in saved.actions] == [ActionKind.MEDIA_PLAY_PAUSE, ActionKind.SNAP_LEFT, ActionKind.SNAP_RIGHT]
        assert not runtime.armed
        editor.run.click()
        assert editor._future is not None
        editor._future.result(timeout=2)
        editor._poll_run()
        assert editor.status.text() == "Workflow failed"
        assert calls == [ActionKind.MEDIA_PLAY_PAUSE, ActionKind.SNAP_LEFT]
        editor.close()
        app.processEvents()
