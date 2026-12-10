"""QML cursor settings backed by the existing per-user preferences."""

from pathlib import Path

from PySide6.QtCore import QObject, Property, QSettings, QUrl, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from gesturepc.gestures.features import PoseMode
from gesturepc.gestures.registration import GestureTemplate
from gesturepc.runtime.cursor import CursorController, CursorSettings
from gesturepc.storage.gestures import GestureStore


class CursorPreferences(QObject):
    changed = Signal()

    def __init__(self, store: GestureStore, cursor: CursorController, preferences: QSettings) -> None:
        super().__init__()
        self._store, self._cursor, self._preferences = store, cursor, preferences
        self._toggle = preferences.value("cursor/toggle", 0, type=int)
        self._click = preferences.value("cursor/click", 0, type=int)
        self._smooth = preferences.value("cursor/smooth", True, type=bool)
        self._poses: dict[int, GestureTemplate] = {}
        self.reload()

    def _click_poses(self) -> list[GestureTemplate]:
        toggle = self._poses.get(self._toggle)
        if toggle is None:
            return []
        return [pose for pose in self._poses.values() if pose.mode is toggle.mode and pose.id != toggle.id]

    @Property("QVariantMap", notify=changed)
    def view(self) -> dict:
        return {
            "toggleKey": self._toggle,
            "clickKey": self._click,
            "smooth": self._smooth,
            "togglePoses": [{"key": pose.id, "label": f"{pose.name} · {pose.mode.value}"} for pose in self._poses.values()],
            "clickPoses": [{"key": pose.id, "label": pose.name} for pose in self._click_poses()],
        }

    @Slot()
    def reload(self) -> None:
        self._poses = {pose.id: pose for pose in self._store.list_all() if pose.mode is not PoseMode.BOTH}
        self._apply()

    @Slot(int)
    def selectToggle(self, key: int) -> None:
        if key != self._toggle:
            self._toggle = key
            self._apply()

    @Slot(int)
    def selectClick(self, key: int) -> None:
        if key != self._click:
            self._click = key
            self._apply()

    @Slot(bool)
    def setSmoothing(self, enabled: bool) -> None:
        if enabled != self._smooth:
            self._smooth = enabled
            self._apply()

    def _apply(self) -> None:
        toggle = self._poses.get(self._toggle)
        if toggle is None:
            self._toggle = 0
        if self._click and all(pose.id != self._click for pose in self._click_poses()):
            self._click = 0

        self._preferences.setValue("cursor/toggle", self._toggle)
        self._preferences.setValue("cursor/click", self._click)
        self._preferences.setValue("cursor/smooth", self._smooth)
        settings = CursorSettings(self._toggle, self._click or None, toggle.mode, self._smooth) if toggle is not None else None
        self._cursor.configure(settings)
        self.changed.emit()


class CursorSettingsDialog(QDialog):
    def __init__(self, preferences: CursorPreferences, parent: QWidget) -> None:
        super().__init__(parent)
        self.preferences = preferences
        self.setWindowTitle("Settings")
        self.setMinimumSize(420, 388)
        self.resize(468, 392)

        self.quick = QQuickWidget(self)
        self.quick.setClearColor(QColor("#101114"))
        self.quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self.quick.rootContext().setContextProperty("cursorPreferences", preferences)
        self.quick.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("qml") / "CursorSettings.qml")))
        if self.quick.status() == QQuickWidget.Status.Error:
            raise RuntimeError("Unable to load Settings: " + "; ".join(error.toString() for error in self.quick.errors()))
        self.quick.rootObject().dismissRequested.connect(self.accept)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.quick)
