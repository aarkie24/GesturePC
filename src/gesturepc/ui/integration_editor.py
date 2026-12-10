"""Create gesture bindings with optional application context."""

import ntpath
import sqlite3

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QVBoxLayout, QWidget

from gesturepc.gestures.features import PoseMode
from gesturepc.storage.gestures import GestureStore
from gesturepc.storage.integrations import IntegrationStore
from gesturepc.storage.workflows import WorkflowStore


class IntegrationEditor(QWidget):
    def __init__(self, integrations: IntegrationStore, gestures: GestureStore, workflows: WorkflowStore) -> None:
        super().__init__()
        self._integrations, self._gestures, self._workflows = integrations, gestures, workflows
        self.trigger = QComboBox()
        self.partner = QComboBox()
        self.workflow = QComboBox()
        self.application = QLineEdit()
        self.application.setPlaceholderText("Leave blank for a base binding")
        self.site = QLineEdit()
        self.site.setPlaceholderText("example.com")
        self.saved = QListWidget()
        self.saved.setAccessibleName("Saved integrations")
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.save = QPushButton("Save Integration")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        self.save.clicked.connect(self._save)
        self.trigger.currentIndexChanged.connect(self._reload_partners)

        context = QHBoxLayout()
        context.addWidget(self.application, 1)
        context.addWidget(browse)
        details = QFormLayout()
        details.addRow("Gesture", self.trigger)
        details.addRow("Second hand (optional)", self.partner)
        details.addRow("Workflow", self.workflow)
        details.addRow("Application (optional)", context)
        details.addRow("Chrome site (optional)", self.site)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.addLayout(details)
        layout.addWidget(self.save)
        layout.addWidget(self.status)
        layout.addWidget(QLabel("Saved integrations"))
        layout.addWidget(self.saved, 1)
        self.reload()

    @Slot()
    def reload(self) -> None:
        old_gesture, old_workflow = self.trigger.currentData(), self.workflow.currentData()
        self._poses = {gesture.id: gesture for gesture in self._gestures.list_all()}
        workflows = {workflow.id: workflow.name for workflow in self._workflows.list_all()}
        self.trigger.blockSignals(True)
        try:
            self.trigger.clear()
            for pose in self._poses.values():
                self.trigger.addItem(f"{pose.name} · {pose.mode.value}", pose.id)
            index = self.trigger.findData(old_gesture)
            if index >= 0:
                self.trigger.setCurrentIndex(index)
        finally:
            self.trigger.blockSignals(False)
        self._reload_partners()
        self.workflow.clear()
        for key, name in workflows.items():
            self.workflow.addItem(name, key)
        index = self.workflow.findData(old_workflow)
        if index >= 0:
            self.workflow.setCurrentIndex(index)
        self.save.setEnabled(bool(self._poses and workflows))
        self.saved.clear()
        for integration in self._integrations.list_all():
            names = " + ".join(self._poses[key].name for key in integration.trigger)
            context = integration.site or (ntpath.basename(integration.app) if integration.app else "Base binding")
            self.saved.addItem(f"{names} → {workflows[integration.workflow_id]} · {context}")

    @Slot()
    def _reload_partners(self) -> None:
        self.partner.clear()
        self.partner.addItem("No second pose", None)
        selected = self._poses.get(self.trigger.currentData())
        if selected is not None and selected.mode is not PoseMode.BOTH:
            other = PoseMode.RIGHT if selected.mode is PoseMode.LEFT else PoseMode.LEFT
            for pose in self._poses.values():
                if pose.mode is other:
                    self.partner.addItem(pose.name, pose.id)
        self.partner.setEnabled(self.partner.count() > 1)

    @Slot()
    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select application", self.application.text(), "Windows applications (*.exe)")
        if path:
            self.application.setText(path)

    @Slot()
    def _save(self) -> None:
        first, second, workflow = self.trigger.currentData(), self.partner.currentData(), self.workflow.currentData()
        if first is None or workflow is None:
            return
        executable = self.application.text().strip()
        if executable and (not ntpath.isabs(executable) or not executable.lower().endswith(".exe")):
            self.status.setText("Choose a full path to a Windows application, or leave the context blank.")
            return
        try:
            self._integrations.create((first, second) if second is not None else (first,), workflow, executable or None, hostname=self.site.text() or None)
        except (ValueError, sqlite3.Error) as error:
            self.status.setText(str(error))
            return
        self.reload()
        self.status.setText("Integration saved.")
