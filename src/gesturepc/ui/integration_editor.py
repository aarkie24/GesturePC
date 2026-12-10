"""Connect the QML Integrations tab to saved gestures, context, and workflows."""

import ntpath
from pathlib import Path
import sqlite3

from PySide6.QtCore import Property, QUrl, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QFileDialog, QVBoxLayout, QWidget

from gesturepc.gestures.features import PoseMode
from gesturepc.storage.gestures import GestureStore
from gesturepc.storage.integrations import IntegrationStore
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.workflows.actions import validate_executable


class IntegrationEditor(QWidget):
    choices_changed = Signal()
    bindings_changed = Signal()
    status_changed = Signal()

    def __init__(self, integrations: IntegrationStore, gestures: GestureStore, workflows: WorkflowStore) -> None:
        super().__init__()
        self._integrations, self._gestures, self._workflows = integrations, gestures, workflows
        self._choices: dict[str, list[dict]] = {}
        self._bindings: list[dict] = []
        self._status = {"message": "", "tone": "neutral"}
        self.reload()

        self.quick = QQuickWidget(self)
        self.quick.setClearColor(QColor("#101114"))
        self.quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self.quick.rootContext().setContextProperty("integrationStudio", self)
        self.quick.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("qml") / "Integrations.qml")))
        if self.quick.status() == QQuickWidget.Status.Error:
            raise RuntimeError("Unable to load Integrations: " + "; ".join(error.toString() for error in self.quick.errors()))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.quick)

    @Property("QVariantMap", notify=choices_changed)
    def choices(self) -> dict[str, list[dict]]:
        return self._choices

    @Property("QVariantList", notify=bindings_changed)
    def bindings(self) -> list[dict]:
        return self._bindings

    @Property("QVariantMap", notify=status_changed)
    def status(self) -> dict:
        return self._status

    @Slot()
    def reload(self) -> None:
        poses = self._gestures.list_all()
        workflows = self._workflows.list_all()
        by_id = {pose.id: pose for pose in poses}
        workflow_names = {workflow.id: workflow.name for workflow in workflows}
        self._choices = {
            "single": [{"key": pose.id, "label": f"{pose.name} · {pose.mode.value}"} for pose in poses],
            "left": [{"key": pose.id, "label": pose.name} for pose in poses if pose.mode is PoseMode.LEFT],
            "right": [{"key": pose.id, "label": pose.name} for pose in poses if pose.mode is PoseMode.RIGHT],
            "workflows": [{"key": workflow.id, "label": workflow.name} for workflow in workflows],
        }
        self._bindings = [
            {
                "key": binding.id,
                "trigger": " + ".join(
                    pose.name for pose in sorted((by_id[key] for key in binding.trigger), key=lambda pose: pose.mode.value)
                ),
                "workflow": workflow_names[binding.workflow_id],
                "context": binding.site or (ntpath.basename(binding.app) if binding.app else "No context"),
                "detail": binding.site or binding.app or "",
                "glyph": "globe" if binding.site else "window" if binding.app else "",
            }
            for binding in self._integrations.list_all()
        ]
        self.choices_changed.emit()
        self.bindings_changed.emit()

    def _report(self, message: str, tone: str = "neutral") -> None:
        self._status = {"message": message, "tone": tone}
        self.status_changed.emit()

    @Slot()
    def clearStatus(self) -> None:
        if self._status["message"]:
            self._report("")

    @Slot(str, result=str)
    def browseApplication(self, current_path: str) -> str:
        path, _ = QFileDialog.getOpenFileName(self, "Select application", current_path, "Windows applications (*.exe)")
        return path or current_path

    @Slot(int, int, int, str, str)
    def saveBinding(self, first: int, second: int, workflow: int, context: str, value: str) -> None:
        try:
            application, hostname = None, None
            if context == "app":
                application = validate_executable(value)
            elif context == "site":
                hostname = value.strip()
                if not hostname:
                    raise ValueError("Enter a Chrome hostname such as example.com.")
            elif context != "base":
                raise ValueError("Choose no context, a Windows app, or a Chrome site.")
            self._integrations.create((first, second) if second else (first,), workflow, application, hostname=hostname)
        except (ValueError, sqlite3.Error) as error:
            self._report(str(error), "error")
            return
        self.reload()
        self._report("Integration saved.", "success")
