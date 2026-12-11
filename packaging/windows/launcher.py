"""Entry point for the self-contained Windows download."""

from pathlib import Path
import sys

from gesturepc.app import main


def check_bundle(model: Path) -> None:
    """Exercise packaged native libraries and QML without opening a real camera."""
    from tempfile import TemporaryDirectory

    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    from gesturepc.camera.model import check_model
    from gesturepc.ui import desktop

    check_model(model)
    app = QApplication(["GesturePC", "-platform", "offscreen"])
    with TemporaryDirectory() as folder, desktop.WorkflowRunner(lambda action: None) as runner:
        database = Path(folder) / "check.sqlite"
        store = desktop.GestureStore(database)
        workflows = desktop.WorkflowStore(database)
        bindings = desktop.IntegrationStore(database)
        monitor = desktop.LiveMonitor(lambda: None)
        runtime = desktop.RuntimeController(runner)
        tabs = desktop.DesktopTabs(
            monitor, desktop.GestureManager(monitor, store),
            desktop.GestureTest(monitor, store, desktop.StaticMatcher()),
            desktop.WorkflowEditor(workflows, runtime), runtime,
            desktop.IntegrationEditor(bindings, store, workflows),
        )
        settings = QSettings(str(Path(folder) / "check.ini"), QSettings.Format.IniFormat)
        cursor = desktop.CursorController(desktop.WindowsPointer(), runtime.pointer_action)
        preferences = desktop.CursorPreferences(store, cursor, settings)
        window = desktop.DesktopWindow(tabs, runtime.emergency_stop, preferences)
        window.show()
        for page in window.sidebar_state.pages:
            window.sidebar_state.navigate(page["index"])
            app.processEvents()
        window.sidebar_state.openSettings()
        app.processEvents()
        if runtime.armed or monitor.camera_active or not window.settings.isVisible():
            raise RuntimeError("Unexpected desktop startup state")
        window.settings.close()
        window.close()


if __name__ == "__main__":
    model = Path(__file__).with_name("hand_landmarker.task")
    if sys.argv[1:] == ["--self-test"]:
        check_bundle(model)
    else:
        raise SystemExit(main(["--model", str(model), *sys.argv[1:]]))
