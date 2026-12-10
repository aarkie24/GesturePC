"""QML sidebar hosting the existing desktop pages and cursor settings."""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, Property, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QCloseEvent
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QHBoxLayout, QTabWidget, QWidget

from gesturepc.ui.cursor_settings import CursorPreferences, CursorSettingsDialog


WORKSPACE = (
    ("Live Monitor", "Live Monitor", "monitor"),
    ("Gesture Registration", "Gesture Studio", "hand"),
    ("Workflow Editor", "Workflow Studio", "workflow"),
    ("Integrations", "Integrations", "plug"),
    ("Gesture Testing", "Testing Studio", "scan"),
)


class SidebarState(QObject):
    current_changed = Signal()

    def __init__(self, tabs: QTabWidget, settings: Callable[[], None], parent: QObject) -> None:
        super().__init__(parent)
        self._tabs = tabs
        self._settings = settings
        by_label = {tabs.tabText(index): index for index in range(tabs.count())}
        self._pages = [{"name": name, "icon": icon, "index": by_label[label]}
                       for label, name, icon in WORKSPACE if label in by_label]
        tabs.currentChanged.connect(lambda _: self.current_changed.emit())

    @Property("QVariantList", constant=True)
    def pages(self) -> list[dict]:
        return self._pages

    @Property(int, notify=current_changed)
    def currentIndex(self) -> int:
        return self._tabs.currentIndex()

    @Slot(int)
    def navigate(self, index: int) -> None:
        self._tabs.setCurrentIndex(index)

    @Slot()
    def openSettings(self) -> None:
        self._settings()


class DesktopWindow(QWidget):
    def __init__(self, tabs: QTabWidget, stop_live: Callable[[], None], cursor_preferences: CursorPreferences) -> None:
        super().__init__()
        self.tabs = tabs
        tabs.tabBar().hide()
        tabs.setStyleSheet("QTabWidget::pane { border: 0; }")
        self.settings = CursorSettingsDialog(cursor_preferences, self)

        def open_settings() -> None:
            stop_live()
            self.settings.open()

        self.sidebar_state = SidebarState(tabs, open_settings, self)
        self.sidebar = QQuickWidget(self)
        self.sidebar.setFixedWidth(188)
        self.sidebar.setClearColor(QColor("#14151A"))
        self.sidebar.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self.sidebar.rootContext().setContextProperty("sidebarState", self.sidebar_state)
        self.sidebar.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("qml") / "Sidebar.qml")))
        if self.sidebar.status() == QQuickWidget.Status.Error:
            raise RuntimeError("Unable to load sidebar: " + "; ".join(error.toString() for error in self.sidebar.errors()))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar)
        layout.addWidget(tabs, 1)
        self.setMinimumSize(760, 540)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.tabs.close():
            event.accept()
        else:
            event.ignore()
