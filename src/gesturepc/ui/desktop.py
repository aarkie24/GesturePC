"""Native desktop entry point for GesturePC."""

from concurrent.futures import Future
from contextlib import ExitStack
import ntpath
from pathlib import Path
import sqlite3
import sys

from PySide6.QtCore import QSettings, QStandardPaths, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QTabWidget

from gesturepc.adapters.windows.actions import WindowsActions
from gesturepc.adapters.windows.chrome_context import ChromeSiteSnapshot, chrome_state_dir, foreground_window
from gesturepc.adapters.windows.foreground import ForegroundApplication
from gesturepc.adapters.windows.hotkey import GlobalStopHotkey
from gesturepc.adapters.windows.pointer import WindowsPointer
from gesturepc.camera.backends import create_pipeline
from gesturepc.camera.pipeline import PreviewFrame
from gesturepc.gestures.matcher import StaticMatcher
from gesturepc.storage.gestures import GestureStore
from gesturepc.storage.integrations import IntegrationStore, app_identity, is_chrome
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.runtime.controller import RuntimeController
from gesturepc.runtime.cursor import CursorController
from gesturepc.runtime.live import LiveRouter
from gesturepc.ui.cursor_settings import CursorPreferences
from gesturepc.ui.gesture_manager import GestureManager
from gesturepc.ui.gesture_test import GestureTest
from gesturepc.ui.integration_editor import IntegrationEditor
from gesturepc.ui.monitor import LiveMonitor
from gesturepc.ui.shell import DesktopWindow
from gesturepc.ui.workflow_editor import WorkflowEditor
from gesturepc.workflows.runner import RunResult, RunStatus, WorkflowRunner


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
            editor.report(str(error), "warning")
        tabs = DesktopTabs(monitor, gestures, gesture_test, editor, runtime, binding_editor)
        cursor = CursorController(WindowsPointer(), runtime.pointer_action)
        browser = ChromeSiteSnapshot(chrome_state_dir() / "active-site.json", foreground_window())
        router = LiveRouter(runtime, integrations, workflows, matcher, ForegroundApplication(), cursor=cursor, chrome_site=browser)
        _connect_live(tabs, gestures, store, runtime, router, editor)
        def disarm_for_settings() -> None:
            if runtime.armed:
                runtime.emergency_stop()

        cursor_preferences = CursorPreferences(store, cursor, QSettings("GesturePC", "GesturePC"))
        gestures.templates_changed.connect(cursor_preferences.reload)
        window = DesktopWindow(tabs, disarm_for_settings, cursor_preferences)
        window.setWindowTitle("GesturePC")
        available = app.primaryScreen().availableGeometry()
        window.resize(min(1160, available.width()), min(740, available.height()))
        window.show()
        return app.exec()


def _connect_live(
    window: DesktopTabs, gestures: GestureManager, store: GestureStore, runtime: RuntimeController,
    router: LiveRouter, editor: WorkflowEditor,
) -> None:
    monitor = window.monitor
    state = monitor.presentation
    templates = store.list_all()
    future: Future[RunResult] | None = None
    feedback = ""
    last_gesture: int | None = None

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

    def observe(preview: PreviewFrame) -> None:
        nonlocal feedback, last_gesture
        if window.currentWidget() is not monitor:
            router.reset()
            return
        try:
            matches = router.recognize(preview, templates)
            accepted = max((match for match in matches if match.rejection is None), key=lambda match: match.score, default=None)
            if accepted is None:
                near = max(matches, key=lambda match: match.score, default=None)
                state.update(gesture="No gesture", gestureDetail=(near.rejection or "") if near else "",
                             recognitionTone="warning" if near else "neutral")
                last_gesture = None
            else:
                pose = accepted.gesture
                state.update(gesture=pose.name, gestureDetail=f"{accepted.score:.0%} similarity · {pose.mode.value}", recognitionTone="match")
                if pose.id != last_gesture:
                    state.log("Recognition", f"{pose.name} detected", "recognition")
                    last_gesture = pose.id
            admitted = router.process(preview, templates, matches=matches)
        except (KeyError, RuntimeError, ValueError, sqlite3.Error) as error:
            runtime.emergency_stop()
            router.reset()
            feedback = f"Live stopped: {error}"
            return
        if admitted is not None:
            track_run(router.last_workflow_name, admitted)

    def finish_run() -> None:
        nonlocal future
        if future is not None and future.done():
            result = future.result()
            detail, tone = {
                RunStatus.SUCCEEDED: ("Completed", "success"), RunStatus.CANCELLED: ("Cancelled", "neutral"),
                RunStatus.FAILED: ("Failed", "error"),
            }[result.status]
            state.update(workflowDetail=detail, workflowTone=tone)
            state.log("Workflow", f"{state.state['workflow']} {detail.lower()}", tone)
            future = None

    def track_run(name: str, admitted: Future[RunResult]) -> None:
        nonlocal future
        finish_run()
        future = admitted
        state.update(workflow=name, workflowDetail="Running", workflowTone="neutral")
        state.log("Workflow", f"{name} started")

    def refresh() -> None:
        router.tick()
        finish_run()
        armed = runtime.armed
        if state.state["live"] != armed:
            state.log("Runtime", "Live automation enabled" if armed else "Live automation stopped")
        state.update(live=armed, liveAvailable=runtime.stop_available,
                     feedback=feedback or ("Emergency stop hotkey unavailable" if not runtime.stop_available else ""))
        if window.currentWidget() is monitor:
            executable, site = router.foreground_context()
            if executable:
                own_app = app_identity(executable) == app_identity(sys.executable)
                application = "GesturePC" if own_app else "Google Chrome" if is_chrome(executable) else ntpath.splitext(ntpath.basename(executable))[0]
                state.update(application=application, contextDetail=site or ntpath.basename(executable))
            else:
                state.update(application="No active application", contextDetail="")
        if router.cursor is not None:
            cursor_status = "Cursor waiting for hand" if router.cursor.paused else "Cursor on" if router.cursor.active else "Cursor off"
            state.update(cursor=cursor_status)

    def camera_changed(active: bool) -> None:
        nonlocal last_gesture
        if not active:
            last_gesture = None
            if runtime.armed:
                runtime.emergency_stop()
                router.reset()

    state.live_requested.connect(toggle)
    monitor.preview_received.connect(observe)
    monitor.camera_activity_changed.connect(camera_changed)
    gestures.templates_changed.connect(reload_templates)
    editor.run_started.connect(track_run)
    timer = QTimer(window, interval=150)
    timer.timeout.connect(refresh)
    timer.start()
    refresh()
