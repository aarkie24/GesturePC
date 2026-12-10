"""Native desktop entry point for GesturePC."""

from contextlib import ExitStack
from pathlib import Path
import sqlite3

from PySide6.QtCore import QSettings, QStandardPaths, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QTabWidget

from gesturepc.adapters.windows.actions import WindowsActions
from gesturepc.adapters.windows.chrome_context import ChromeSiteSnapshot, chrome_state_dir, foreground_window
from gesturepc.adapters.windows.foreground import ForegroundApplication
from gesturepc.adapters.windows.hotkey import GlobalStopHotkey
from gesturepc.adapters.windows.pointer import WindowsPointer
from gesturepc.camera.backends import create_pipeline
from gesturepc.gestures.matcher import StaticMatcher
from gesturepc.gestures.features import PoseMode
from gesturepc.storage.gestures import GestureStore
from gesturepc.storage.integrations import IntegrationStore
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.runtime.controller import RuntimeController
from gesturepc.runtime.cursor import CursorController, CursorSettings
from gesturepc.runtime.live import LiveRouter
from gesturepc.ui.gesture_manager import GestureManager
from gesturepc.ui.gesture_test import GestureTest
from gesturepc.ui.integration_editor import IntegrationEditor
from gesturepc.ui.monitor import LiveMonitor
from gesturepc.ui.workflow_editor import WorkflowEditor
from gesturepc.workflows.runner import RunStatus, WorkflowRunner


STYLE = """
QWidget { background: #111827; color: #e9eef8; font-size: 14px; }
QLabel#viewTitle { font-size: 26px; font-weight: 650; }
QFrame#monitorPanel { background: #172135; border: 1px solid #28364f; border-radius: 8px; }
QFrame#monitorPanel QLabel { background: transparent; }
QLabel#fieldName { color: #aab8cd; font-size: 12px; }
QPushButton { background: #305493; border: 1px solid #537bc2; border-radius: 5px; padding: 8px 10px; }
QPushButton:hover { background: #3c64a8; }
QPushButton:focus { border: 2px solid #adc8ff; }
"""


class DesktopTabs(QTabWidget):
    def __init__(
        self, monitor: LiveMonitor, gestures: GestureManager, gesture_test: GestureTest | None = None,
        workflow_editor: WorkflowEditor | None = None, runtime: RuntimeController | None = None,
        integrations: IntegrationEditor | None = None,
    ) -> None:
        super().__init__()
        self.monitor = monitor
        self.addTab(monitor, "Live Monitor")
        self.addTab(gestures, "Gesture Registration")
        if gesture_test is not None:
            self.addTab(gesture_test, "Gesture Testing")
        if workflow_editor is not None:
            self.addTab(workflow_editor, "Workflow Editor")
        if integrations is not None:
            self.addTab(integrations, "Integrations")
        if runtime is not None and gesture_test is not None:
            def stop_on_camera_test(index: int) -> None:
                if self.widget(index) in (gesture_test, gestures) or runtime.armed and self.widget(index) is not monitor:
                    runtime.emergency_stop()

            self.currentChanged.connect(stop_on_camera_test)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.monitor.stop_camera():
            event.accept()
        else:
            event.ignore()


def run_desktop(model_path: Path, camera_index: int) -> int:
    app = QApplication([])
    app.setApplicationName("GesturePC")
    app.setStyleSheet(STYLE)
    monitor = LiveMonitor(lambda: create_pipeline(model_path, camera_index))
    data_dir = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    data_dir.mkdir(parents=True, exist_ok=True)
    database = data_dir / "gesturepc.sqlite"
    store = GestureStore(database)
    gestures = GestureManager(monitor, store)
    matcher = StaticMatcher()
    gesture_test = GestureTest(monitor, store, matcher)
    gestures.templates_changed.connect(gesture_test.reload_templates)
    with ExitStack() as stack:
        runner = stack.enter_context(WorkflowRunner(WindowsActions()))
        runtime = RuntimeController(runner)
        workflows = WorkflowStore(database)
        integrations = IntegrationStore(database)
        editor = WorkflowEditor(workflows, runtime)
        binding_editor = IntegrationEditor(integrations, store, workflows)
        gestures.templates_changed.connect(binding_editor.reload)
        editor.workflows_changed.connect(binding_editor.reload)
        try:
            stack.enter_context(GlobalStopHotkey(runtime.emergency_stop, runtime.set_stop_available))
        except RuntimeError as error:
            editor.status.setText(str(error))
        window = DesktopTabs(monitor, gestures, gesture_test, editor, runtime, binding_editor)
        cursor = CursorController(WindowsPointer(), runtime.pointer_action)
        browser = ChromeSiteSnapshot(chrome_state_dir() / "active-site.json", foreground_window())
        router = LiveRouter(runtime, integrations, workflows, matcher, ForegroundApplication(), cursor=cursor, chrome_site=browser)
        _connect_live(window, gestures, store, runtime, router)
        _connect_cursor_controls(monitor, gestures, store, cursor)
        window.setWindowTitle("GesturePC")
        window.resize(900, 570)
        window.show()
        return app.exec()


def _connect_live(window: DesktopTabs, gestures: GestureManager, store: GestureStore, runtime: RuntimeController, router: LiveRouter) -> None:
    monitor = window.monitor
    templates = store.list_all()
    future = None
    feedback = ""

    def reload_templates() -> None:
        nonlocal templates
        templates = store.list_all()
        router.reset()

    def toggle() -> None:
        nonlocal feedback
        feedback = ""
        router.reset()
        if runtime.armed:
            runtime.emergency_stop()
        else:
            try:
                runtime.enable_live()
            except RuntimeError as error:
                feedback = str(error)
        refresh()

    def observe(preview) -> None:
        nonlocal future, feedback
        if window.currentWidget() is not monitor:
            router.reset()
            return
        try:
            admitted = router.process(preview, templates)
        except (KeyError, RuntimeError, ValueError, sqlite3.Error) as error:
            runtime.emergency_stop()
            router.reset()
            feedback = f"Live stopped: {error}"
            return
        if admitted is not None:
            future = admitted
            feedback = "Workflow running"

    def refresh() -> None:
        nonlocal future, feedback
        router.tick()
        if future is not None and future.done():
            result = future.result()
            feedback = {
                RunStatus.SUCCEEDED: "Workflow completed", RunStatus.CANCELLED: "Workflow cancelled",
                RunStatus.FAILED: "Workflow failed",
            }[result.status]
            future = None
        state = "Live on" if runtime.armed else "Live off"
        if not runtime.stop_available and not feedback:
            state += " · stop hotkey unavailable"
        monitor.automation_status.setText(f"{state}\n{feedback}" if feedback else state)
        monitor.live_button.setText("Disable Live" if runtime.armed else "Enable Live")
        if router.cursor is not None:
            monitor.cursor_toggle.setEnabled(not runtime.armed)
            monitor.cursor_click.setEnabled(not runtime.armed)
            monitor.cursor_smoothing.setEnabled(not runtime.armed)
            cursor_status = "Cursor waiting for hand" if router.cursor.paused else "Cursor on" if router.cursor.active else "Cursor off"
            monitor.cursor_status.setText(cursor_status)

    def camera_changed(active: bool) -> None:
        if not active and runtime.armed:
            runtime.emergency_stop()
            router.reset()

    monitor.live_button.clicked.connect(toggle)
    monitor.live_button.show()
    monitor.preview_received.connect(observe)
    monitor.camera_activity_changed.connect(camera_changed)
    gestures.templates_changed.connect(reload_templates)
    timer = QTimer(window, interval=150)
    timer.timeout.connect(refresh)
    timer.start()
    refresh()


def _connect_cursor_controls(monitor: LiveMonitor, gestures: GestureManager, store: GestureStore, cursor: CursorController) -> None:
    preferences = QSettings("GesturePC", "GesturePC")
    toggle, click = monitor.cursor_toggle, monitor.cursor_click
    monitor.cursor_smoothing.setChecked(preferences.value("cursor/smooth", True, type=bool))

    def populate_click(selected: int) -> None:
        click.blockSignals(True)
        click.clear()
        click.addItem("No click pose", 0)
        toggle_id = toggle.currentData()
        templates = store.list_all()
        source = next((gesture for gesture in templates if gesture.id == toggle_id), None)
        if source is not None:
            for gesture in templates:
                if gesture.mode is source.mode and gesture.id != source.id:
                    click.addItem(gesture.name, gesture.id)
        click.setCurrentIndex(max(0, click.findData(selected)))
        click.blockSignals(False)

    def apply() -> None:
        toggle_id, click_id = toggle.currentData(), click.currentData()
        preferences.setValue("cursor/toggle", toggle_id)
        preferences.setValue("cursor/click", click_id)
        preferences.setValue("cursor/smooth", monitor.cursor_smoothing.isChecked())
        gesture = store.get(toggle_id) if toggle_id else None
        cursor.configure(CursorSettings(toggle_id, click_id or None, gesture.mode, monitor.cursor_smoothing.isChecked()) if gesture else None)

    def reload() -> None:
        previous = preferences.value("cursor/toggle", 0, type=int)
        toggle.blockSignals(True)
        toggle.clear()
        toggle.addItem("No toggle pose", 0)
        for gesture in store.list_all():
            if gesture.mode is not PoseMode.BOTH:
                toggle.addItem(f"{gesture.name} · {gesture.mode.value}", gesture.id)
        toggle.setCurrentIndex(max(0, toggle.findData(previous)))
        toggle.blockSignals(False)
        populate_click(preferences.value("cursor/click", 0, type=int))
        apply()

    def changed() -> None:
        populate_click(click.currentData() or 0)
        apply()

    toggle.currentIndexChanged.connect(changed)
    click.currentIndexChanged.connect(apply)
    monitor.cursor_smoothing.toggled.connect(apply)
    gestures.templates_changed.connect(reload)
    monitor.cursor_controls.show()
    reload()
