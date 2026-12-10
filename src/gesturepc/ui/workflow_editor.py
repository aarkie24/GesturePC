"""Edit ordered workflows and run a saved workflow explicitly."""

import sqlite3
from concurrent.futures import Future

from PySide6.QtCore import QTimer, Qt, Signal, Slot
from PySide6.QtWidgets import QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget

from gesturepc.runtime.controller import RuntimeController
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.workflows.actions import Action, ActionKind
from gesturepc.workflows.runner import RunResult, RunStatus


ACTION_NAMES = {
    ActionKind.MINIMIZE_ALL: "Minimize All Windows",
    ActionKind.SNAP_LEFT: "Snap Window Left",
    ActionKind.SNAP_RIGHT: "Snap Window Right",
    ActionKind.MEDIA_PLAY_PAUSE: "Media Play/Pause",
    ActionKind.OPEN_CHROME_URL: "Open URL in Chrome",
}


class WorkflowEditor(QWidget):
    workflows_changed = Signal()

    def __init__(self, store: WorkflowStore, runtime: RuntimeController) -> None:
        super().__init__()
        self._store = store
        self._runtime = runtime
        self._future: Future[RunResult] | None = None
        self._timer = QTimer(self, interval=80)
        self._timer.timeout.connect(self._poll_run)

        self.saved = QComboBox()
        self.name = QLineEdit()
        self.actions = QListWidget()
        self.actions.setAccessibleName("Ordered workflow actions")
        self.action_choice = QComboBox()
        for kind, label in ACTION_NAMES.items():
            self.action_choice.addItem(label, kind.value)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://www.example.com")
        self.url.setAccessibleName("Chrome URL")
        self.url.hide()
        self.action_choice.currentIndexChanged.connect(self._action_changed)
        self.save = QPushButton("Save Workflow")
        self.run = QPushButton("Run Saved Workflow")
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.save.clicked.connect(self._save)
        self.run.clicked.connect(self._run)
        self.saved.currentIndexChanged.connect(self._load_selection)

        header = QFormLayout()
        header.addRow("Saved workflow", self.saved)
        header.addRow("Name", self.name)
        edit = QHBoxLayout()
        edit.addWidget(self.action_choice, 1)
        edit.addWidget(self.url, 2)
        for label, command in (("Add Step", self._add_selected), ("Move Up", lambda: self._move(-1)),
                               ("Move Down", lambda: self._move(1)), ("Remove Step", self._remove)):
            button = QPushButton(label)
            button.clicked.connect(command)
            edit.addWidget(button)
        controls = QHBoxLayout()
        controls.addWidget(self.save)
        controls.addWidget(self.run)
        controls.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.addLayout(header)
        layout.addLayout(edit)
        layout.addWidget(self.actions, 1)
        layout.addLayout(controls)
        layout.addWidget(self.status)
        self._reload()

    def _reload(self, selected: int | None = None) -> None:
        self.saved.blockSignals(True)
        try:
            self.saved.clear()
            self.saved.addItem("New workflow", None)
            for workflow in self._store.list_all():
                self.saved.addItem(workflow.name, workflow.id)
            self.saved.setCurrentIndex(max(0, self.saved.findData(selected)))
        finally:
            self.saved.blockSignals(False)
        self._load_selection()

    @Slot()
    def _load_selection(self) -> None:
        key = self.saved.currentData()
        self.actions.clear()
        if key is None:
            self.name.clear()
        else:
            workflow = self._store.get(key)
            self.name.setText(workflow.name)
            for step in workflow.actions:
                self._append(step)
        self.run.setEnabled(key is not None and self._future is None)

    @Slot()
    def _action_changed(self) -> None:
        self.url.setVisible(self.action_choice.currentData() == ActionKind.OPEN_CHROME_URL.value)

    def _append(self, step: Action) -> None:
        label = ACTION_NAMES[step.kind]
        item = QListWidgetItem(f"{label}: {step.url}" if step.url else label)
        item.setData(Qt.ItemDataRole.UserRole, step.to_fields())
        self.actions.addItem(item)

    @Slot()
    def _add_selected(self) -> None:
        kind = self.action_choice.currentData()
        try:
            self._append(Action.from_fields(kind, {"url": self.url.text()} if kind == ActionKind.OPEN_CHROME_URL.value else None))
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.actions.setCurrentRow(self.actions.count() - 1)

    def _move(self, offset: int) -> None:
        row = self.actions.currentRow()
        target = row + offset
        if row >= 0 and 0 <= target < self.actions.count():
            self.actions.insertItem(target, self.actions.takeItem(row))
            self.actions.setCurrentRow(target)

    def _remove(self) -> None:
        if self.actions.currentRow() >= 0:
            self.actions.takeItem(self.actions.currentRow())

    @Slot()
    def _save(self) -> None:
        try:
            fields = [self.actions.item(row).data(Qt.ItemDataRole.UserRole) for row in range(self.actions.count())]
            steps = tuple(Action.from_fields(step["type"], step["parameters"]) for step in fields)
            key = self.saved.currentData()
            workflow = self._store.create(self.name.text(), steps) if key is None else self._store.update(key, self.name.text(), steps)
        except (KeyError, ValueError, sqlite3.Error) as error:
            self.status.setText(str(error))
            return
        self._reload(workflow.id)
        self.status.setText(f"Saved {workflow.name}.")
        self.workflows_changed.emit()

    @Slot()
    def _run(self) -> None:
        key = self.saved.currentData()
        if key is None:
            return
        try:
            self._future = self._runtime.run_manual(self._store.get(key))
        except (KeyError, ValueError, sqlite3.Error) as error:
            self.status.setText(str(error))
            return
        if self._future is None:
            self.status.setText("A workflow is already running." if self._runtime.stop_available else "Emergency stop hotkey is unavailable.")
            return
        self.run.setEnabled(False)
        self.status.setText("Running saved workflow…")
        self._timer.start()

    @Slot()
    def _poll_run(self) -> None:
        if self._future is None or not self._future.done():
            return
        result = self._future.result()
        self._future = None
        self._timer.stop()
        self.run.setEnabled(self.saved.currentData() is not None)
        self.status.setText({
            RunStatus.FAILED: "Workflow failed", RunStatus.CANCELLED: "Workflow cancelled",
            RunStatus.SUCCEEDED: "Workflow completed",
        }[result.status])
