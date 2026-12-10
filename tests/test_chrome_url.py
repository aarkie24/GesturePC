from pathlib import Path

from PySide6.QtWidgets import QApplication
import pytest

from gesturepc.adapters.windows import chrome
from gesturepc.runtime.controller import RuntimeController
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.ui.workflow_editor import WorkflowEditor
from gesturepc.workflows.actions import Action, ActionKind
from gesturepc.workflows.runner import RunStatus, WorkflowRunner


@pytest.mark.parametrize("address", ["javascript:alert(1)", "file:///C:/private", "--incognito", "https://a:b@example.com", "https://example.com\\bad", "https://example.com/a b"])
def test_rejects_non_web_urls_and_credentials(address):
    with pytest.raises(ValueError):
        Action(ActionKind.OPEN_CHROME_URL, address)


def test_browser_receives_url_as_one_argument(monkeypatch):
    calls = []
    executable = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
    monkeypatch.setattr(chrome, "find_chrome", lambda: executable)
    monkeypatch.setattr(chrome.subprocess, "Popen", lambda args: calls.append(args))
    chrome.open_chrome_url("https://example.com/watch?v=1&second=2")
    assert calls == [[str(executable), "https://example.com/watch?v=1&second=2"]]


def test_editor_stores_distinct_urls_and_dispatches_saved_url(tmp_path):
    app = QApplication.instance() or QApplication(["gesturepc-test", "-platform", "offscreen"])
    store = WorkflowStore(tmp_path / "workflow.sqlite")
    calls = []
    with WorkflowRunner(calls.append) as runner:
        runtime = RuntimeController(runner)
        runtime.set_stop_available(True)
        editor = WorkflowEditor(store, runtime)
        editor.action_choice.setCurrentIndex(editor.action_choice.findData(ActionKind.OPEN_CHROME_URL.value))
        editor.name.setText("Open first site")
        editor.url.setText("https://example.com/one")
        editor._add_selected()
        editor.save.click()
        first = store.list_all()[0]
        second = store.create("Second site", (Action(ActionKind.OPEN_CHROME_URL, "https://example.com/two"),))
        assert first.actions != second.actions
        editor.run.click()
        assert editor._future.result(timeout=2).status == RunStatus.SUCCEEDED
        assert calls == [Action(ActionKind.OPEN_CHROME_URL, "https://example.com/one")]
        editor.close()
        app.processEvents()
