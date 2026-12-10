from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from gesturepc.runtime.controller import RuntimeController
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.ui.workflow_editor import ACTION_NAMES, WorkflowEditor
from gesturepc.workflows.actions import ActionKind
from gesturepc.workflows.runner import WorkflowRunner


def find_item(item, name):
    if item.objectName() == name:
        return item
    for child in item.childItems():
        result = find_item(child, name)
        if result is not None:
            return result
    return None


def test_qml_builder_drag_drops_edits_saves_and_runs_ordered_actions(tmp_path):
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
        editor.resize(970, 740)
        editor.show()
        app.processEvents()

        def item(name):
            result = find_item(editor.quick.quickWindow().contentItem(), name)
            assert result is not None, name
            return result

        def click(name):
            control = item(name)
            point = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
            QTest.mouseClick(editor.quick, Qt.MouseButton.LeftButton, pos=point)
            app.processEvents()

        item("workflowName").forceActiveFocus()
        for character in "Arrange":
            QTest.keyClick(editor.quick, character)
        assert editor.draft["name"] == "Arrange"
        for kind in (ActionKind.SNAP_LEFT, ActionKind.MEDIA_PLAY_PAUSE, ActionKind.SNAP_RIGHT):
            click("addAction")
            item("actionKind").setProperty("currentIndex", list(ACTION_NAMES).index(kind))
            click("applyAction")

        grip = item("actionDragHandle")
        source = grip.mapToScene(QPointF(15, 91)).toPoint()
        target = grip.mapToScene(QPointF(15, 9)).toPoint()
        QTest.mousePress(editor.quick, Qt.MouseButton.LeftButton, pos=source)
        QTest.mouseMove(editor.quick, target)
        assert item("actionSequence").property("dragging")
        QTest.mouseRelease(editor.quick, Qt.MouseButton.LeftButton, pos=target)
        app.processEvents()
        assert [step["kind"] for step in editor.steps] == ["media_play_pause", "snap_left", "snap_right"]

        click("editAction2")
        item("actionKind").setProperty("currentIndex", list(ACTION_NAMES).index(ActionKind.MINIMIZE_ALL))
        click("applyAction")
        click("saveWorkflow")
        (saved,) = store.list_all()
        assert saved.name == "Arrange"
        assert [step.kind for step in saved.actions] == [ActionKind.MEDIA_PLAY_PAUSE, ActionKind.SNAP_LEFT, ActionKind.MINIMIZE_ALL]
        assert not editor.draft["dirty"]
        assert not runtime.armed
        click("runSaved")
        assert editor._future is not None
        editor._future.result(timeout=2)
        editor._poll_run()
        assert item("workflowFeedback").property("text") == "Workflow failed"
        assert calls == [ActionKind.MEDIA_PLAY_PAUSE, ActionKind.SNAP_LEFT]

        click("newWorkflow")
        assert editor.steps == []
        click(f"workflowEntry{saved.id}")
        assert len(editor.steps) == 3
        click("moveDown0")
        assert editor.steps[1]["kind"] == "media_play_pause"
        click("removeAction2")
        assert len(editor.steps) == 2
        assert len(store.get(saved.id).actions) == 3

        click("newWorkflow")
        click("discardDraft")
        assert editor.steps == []
        assert editor.putStep(-1, ActionKind.SNAP_LEFT.value, "", "", "") == ""
        for _ in range(11):
            assert editor.putStep(-1, ActionKind.SNAP_RIGHT.value, "", "", "") == ""
        app.processEvents()
        grip = item("actionDragHandle")
        source = grip.mapToScene(QPointF(15, 24)).toPoint()
        edge = grip.mapToScene(QPointF(15, grip.height() - 2)).toPoint()
        QTest.mousePress(editor.quick, Qt.MouseButton.LeftButton, pos=source)
        QTest.mouseMove(editor.quick, edge)
        for _ in range(40):
            if item("actionSequence").property("insertionSlot") == 12:
                break
            QTest.qWait(25)
        assert item("actionSequence").property("insertionSlot") == 12
        QTest.mouseRelease(editor.quick, Qt.MouseButton.LeftButton, pos=edge)
        assert editor.steps[-1]["kind"] == "snap_left"
        editor.close()
        app.processEvents()
