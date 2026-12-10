import json
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from gesturepc.adapters.windows import installed_apps
from gesturepc.runtime.controller import RuntimeController
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.ui.workflow_editor import ACTION_NAMES, WorkflowEditor
from gesturepc.workflows.actions import Action, ActionKind
from gesturepc.workflows.runner import RunStatus, WorkflowRunner
from test_workflow_editor import find_item


def test_lists_windows_apps_by_name_and_preserves_shell_ids(monkeypatch):
    content = [
        {"Name": "A desktop game", "Id": r"{folder}\Launcher\game.exe"},
        {"Name": "Calculator", "Id": "Microsoft.WindowsCalculator_abc!App"},
        {"Name": "Duplicate ID", "Id": "microsoft.windowscalculator_abc!app"},
        {"Name": "Missing ID"},
    ]
    monkeypatch.setattr(installed_apps, "_shell_apps", lambda script: json.dumps(content))
    assert installed_apps.list_installed_apps() == (
        installed_apps.InstalledApp(r"{folder}\Launcher\game.exe", "A desktop game"),
        installed_apps.InstalledApp("Microsoft.WindowsCalculator_abc!App", "Calculator"),
    )


def test_installed_target_is_data_instead_of_part_of_the_launch_command(monkeypatch):
    calls = []
    app_id = r"{folder}\Game & Launcher\game.exe"

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(installed_apps.subprocess, "run", run)
    installed_apps.launch_app(Action(ActionKind.LAUNCH_APP, app_id=app_id))
    (arguments, options), = calls
    assert app_id not in arguments[-1]
    assert options["env"]["GESTUREPC_LAUNCH_APP_ID"] == app_id
    assert "InvokeVerb('open')" in arguments[-1]
    assert options.get("shell", False) is False


@pytest.mark.parametrize("path", ["game.exe", r"C:game.exe", r"\Games\game.exe", r"C:\Games\run.cmd"])
def test_launch_executable_requires_an_absolute_exe_path(path):
    with pytest.raises(ValueError, match="full path"):
        Action(ActionKind.LAUNCH_APP, executable=path)


def test_launch_executable_checks_file_and_starts_with_no_shell(monkeypatch):
    calls = []
    path = r"C:\Program Files\Example Game\game.exe"
    action = Action(ActionKind.LAUNCH_APP, executable=path)
    monkeypatch.setattr(installed_apps.Path, "is_file", lambda self: False)
    monkeypatch.setattr(installed_apps.subprocess, "Popen", lambda args, **kwargs: calls.append((args, kwargs)))
    with pytest.raises(FileNotFoundError):
        installed_apps.launch_app(action)
    assert calls == []
    monkeypatch.setattr(installed_apps.Path, "is_file", lambda self: True)
    installed_apps.launch_app(action)
    assert calls == [([path], {"cwd": Path(path).parent})]


def test_workflow_editor_uses_installed_apps_first_and_saves_both_target_types(tmp_path):
    app = QApplication.instance() or QApplication(["gesturepc-test", "-platform", "offscreen"])
    store = WorkflowStore(tmp_path / "test.sqlite")
    calls = []
    with WorkflowRunner(calls.append) as runner:
        runtime = RuntimeController(runner)
        runtime.set_stop_available(True)
        editor = WorkflowEditor(store, runtime)
        editor.app_picker._loaded = True
        entries = Future()
        entries.set_result((installed_apps.InstalledApp("Example.App!Main", "Example App"),))
        editor.app_picker._future = entries
        editor.app_picker._receive_apps()

        editor.resize(970, 740)
        editor.show()
        app.processEvents()

        def item(name):
            control = find_item(editor.quick.quickWindow().contentItem(), name)
            assert control is not None, name
            return control

        def click(name):
            control = item(name)
            point = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
            QTest.mouseClick(editor.quick, Qt.MouseButton.LeftButton, pos=point)
            app.processEvents()

        targets = []
        editor.appTargetChosen.connect(lambda app_id, executable, name: targets.append((app_id, executable, name)))
        use_target = editor.app_buttons.button(QDialogButtonBox.StandardButton.Ok)
        click("addAction")
        item("actionKind").setProperty("currentIndex", list(ACTION_NAMES).index(ActionKind.LAUNCH_APP))
        click("chooseApp")
        assert editor.app_dialog.isVisible()
        assert editor.app_picker.source.currentText() == "Installed app"
        editor.setName("Open apps")
        editor.app_picker.apps.setCurrentIndex(0)
        use_target.click()
        assert targets[0] == ("Example.App!Main", "", "Example App")
        click("applyAction")
        assert editor.steps[0]["detail"] == "Example App"
        editor.chooseApp("", "")
        editor.app_picker.source.setCurrentIndex(1)
        editor.app_picker.executable.setText(r"C:\Games\Example.exe")
        use_target.click()
        assert editor.putStep(-1, ActionKind.LAUNCH_APP.value, "", *targets[1][:2]) == ""
        editor.saveWorkflow()
        editor.runSaved()
        assert editor._future.result(timeout=2).status == RunStatus.SUCCEEDED
        assert calls == [Action(ActionKind.LAUNCH_APP, app_id="Example.App!Main"),
                         Action(ActionKind.LAUNCH_APP, executable=r"C:\Games\Example.exe")]
        assert list(store.list_all()[0].actions) == calls
        editor.close()
        app.processEvents()
