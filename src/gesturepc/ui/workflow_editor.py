"""Connect QML Workflow Studio to ordered drafts, storage, and manual runs."""

import sqlite3
from concurrent.futures import Future
from pathlib import Path

from PySide6.QtCore import Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout, QWidget

from gesturepc.runtime.controller import RuntimeController
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.ui.app_picker import AppPicker
from gesturepc.workflows.actions import Action, ActionKind
from gesturepc.workflows.runner import RunResult, RunStatus


ACTION_NAMES = {
    ActionKind.MINIMIZE_ALL: "Minimize All Windows",
    ActionKind.SNAP_LEFT: "Snap Window Left",
    ActionKind.SNAP_RIGHT: "Snap Window Right",
    ActionKind.MEDIA_PLAY_PAUSE: "Media Play/Pause",
    ActionKind.OPEN_CHROME_URL: "Open URL in Chrome",
    ActionKind.LAUNCH_APP: "Launch App",
}


class WorkflowEditor(QWidget):
    workflows_changed = Signal()
    run_started = Signal(str, object)
    draft_changed = Signal()
    steps_changed = Signal()
    status_changed = Signal()
    appTargetChosen = Signal(str, str, str)

    def __init__(self, store: WorkflowStore, runtime: RuntimeController) -> None:
        super().__init__()
        self._store, self._runtime = store, runtime
        self._key = 0
        self._name = ""
        self._actions: list[Action] = []
        self._saved_draft: tuple[str, tuple[Action, ...]] = ("", ())
        self._library: list[dict] = []
        self._status = {"text": "", "tone": "neutral", "running": False}
        self._future: Future[RunResult] | None = None
        self._timer = QTimer(self, interval=80)
        self._timer.timeout.connect(self._poll_run)
        self._reload_library()

        self.app_dialog = QDialog(self)
        self.app_dialog.setWindowTitle("Choose an app")
        self.app_dialog.setMinimumWidth(450)
        self.app_picker = AppPicker()
        self.app_picker.catalog_changed.connect(self.steps_changed)
        self.app_buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.app_buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Use target")
        self.app_buttons.accepted.connect(self._choose_app_target)
        self.app_buttons.rejected.connect(self.app_dialog.reject)
        app_layout = QVBoxLayout(self.app_dialog)
        app_layout.addWidget(self.app_picker)
        app_layout.addWidget(self.app_buttons)

        self.quick = QQuickWidget(self)
        self.quick.setClearColor(QColor("#101114"))
        self.quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self.quick.rootContext().setContextProperty("workflowStudio", self)
        self.quick.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("qml") / "WorkflowStudio.qml")))
        if self.quick.status() == QQuickWidget.Status.Error:
            raise RuntimeError("Unable to load Workflow Studio: " + "; ".join(error.toString() for error in self.quick.errors()))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.quick)

    @Property("QVariantList", constant=True)
    def catalog(self) -> list[dict]:
        return [{"kind": kind.value, "label": label} for kind, label in ACTION_NAMES.items()]

    @Property("QVariantList", notify=workflows_changed)
    def library(self) -> list[dict]:
        return self._library

    @Property("QVariantMap", notify=draft_changed)
    def draft(self) -> dict:
        return {"key": self._key, "name": self._name, "dirty": (self._name, tuple(self._actions)) != self._saved_draft}

    @Property("QVariantList", notify=steps_changed)
    def steps(self) -> list[dict]:
        return [
            {
                "kind": step.kind.value, "label": ACTION_NAMES[step.kind], "url": step.url or "",
                "appId": step.app_id or "", "executable": step.executable or "",
                "detail": step.url or step.executable or self.app_picker.names.get(step.app_id, step.app_id) or "",
            }
            for step in self._actions
        ]

    @Property("QVariantMap", notify=status_changed)
    def status(self) -> dict:
        return self._status

    def report(self, message: str, tone: str = "neutral") -> None:
        self._status = {"text": message, "tone": tone, "running": self._future is not None}
        self.status_changed.emit()

    def _reload_library(self) -> None:
        self._library = [
            {"key": workflow.id, "name": workflow.name, "count": len(workflow.actions)}
            for workflow in self._store.list_all()
        ]

    def _load_draft(self, key: int, name: str, actions: tuple[Action, ...]) -> None:
        self._key, self._name = key, name
        self._actions = list(actions)
        self._saved_draft = name, actions
        self._steps_updated()
        if any(step.app_id for step in actions):
            self.app_picker.ensure_loaded()

    @Slot(int)
    def selectWorkflow(self, key: int) -> None:
        if key and key == self._key:
            return
        try:
            if key:
                workflow = self._store.get(key)
                self._load_draft(workflow.id, workflow.name, workflow.actions)
            else:
                self._load_draft(0, "", ())
        except (KeyError, ValueError, sqlite3.Error) as error:
            self.report(str(error), "error")
            return
        if self._future is None:
            self.report("")

    @Slot(str)
    def setName(self, name: str) -> None:
        if self._name != name:
            self._name = name
            self.draft_changed.emit()

    def _steps_updated(self) -> None:
        self.steps_changed.emit()
        self.draft_changed.emit()

    @Slot(int, str, str, str, str, result=str)
    def putStep(self, index: int, kind: str, url: str, app_id: str, executable: str) -> str:
        try:
            if kind == ActionKind.OPEN_CHROME_URL:
                parameters = {"url": url}
            elif kind == ActionKind.LAUNCH_APP:
                parameters = {"app_id": app_id} if app_id else {"executable": executable} if executable else None
            else:
                parameters = None
            action = Action.from_fields(kind, parameters)
        except ValueError as error:
            return str(error)
        if index == -1:
            self._actions.append(action)
        elif 0 <= index < len(self._actions):
            self._actions[index] = action
        else:
            return "This action is no longer in the workflow."
        self._steps_updated()
        return ""

    @Slot(int, int)
    def moveStep(self, source: int, target: int) -> None:
        if source != target and 0 <= source < len(self._actions) and 0 <= target < len(self._actions):
            self._actions.insert(target, self._actions.pop(source))
            self._steps_updated()

    @Slot(int)
    def removeStep(self, index: int) -> None:
        if 0 <= index < len(self._actions):
            self._actions.pop(index)
            self._steps_updated()

    @Slot(str, str)
    def chooseApp(self, app_id: str, executable: str) -> None:
        self.app_picker.source.setCurrentIndex(1 if executable else 0)
        self.app_picker.executable.setText(executable)
        self.app_picker.apps.setCurrentIndex(self.app_picker.apps.findData(app_id) if app_id else -1)
        self.app_picker.ensure_loaded()
        self.app_dialog.open()

    @Slot()
    def _choose_app_target(self) -> None:
        try:
            step = Action.from_fields(ActionKind.LAUNCH_APP.value, self.app_picker.parameters())
        except ValueError as error:
            self.app_picker.status.setVisible(True)
            self.app_picker.status.setText(str(error))
            return
        label = self.app_picker.names.get(step.app_id, step.app_id) or step.executable
        self.app_dialog.accept()
        self.appTargetChosen.emit(step.app_id or "", step.executable or "", label)

    @Slot()
    def saveWorkflow(self) -> None:
        try:
            steps = tuple(self._actions)
            workflow = self._store.update(self._key, self._name, steps) if self._key else self._store.create(self._name, steps)
        except (KeyError, ValueError, sqlite3.Error) as error:
            self.report(str(error), "error")
            return
        self._load_draft(workflow.id, workflow.name, workflow.actions)
        self._reload_library()
        self.report(f"Saved {workflow.name}.", "success")
        self.workflows_changed.emit()

    @Slot()
    def runSaved(self) -> None:
        if not self._key or self._future is not None:
            return
        try:
            workflow = self._store.get(self._key)
            self._future = self._runtime.run_manual(workflow)
        except (KeyError, ValueError, sqlite3.Error) as error:
            self.report(str(error), "error")
            return
        if self._future is None:
            self.report("A workflow is already running." if self._runtime.stop_available else "Emergency stop hotkey is unavailable.", "warning")
            return
        self.report(f"Running {workflow.name}…")
        self.run_started.emit(workflow.name, self._future)
        self._timer.start()

    @Slot()
    def _poll_run(self) -> None:
        if self._future is None or not self._future.done():
            return
        result = self._future.result()
        self._future = None
        self._timer.stop()
        message, tone = {
            RunStatus.FAILED: ("Workflow failed", "error"), RunStatus.CANCELLED: ("Workflow cancelled", "warning"),
            RunStatus.SUCCEEDED: ("Workflow completed", "success"),
        }[result.status]
        self.report(message, tone)
