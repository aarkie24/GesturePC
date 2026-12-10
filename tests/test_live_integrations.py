import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from gesturepc.camera.pipeline import CapturedFrame, HandLandmarks, PreviewFrame
from gesturepc.gestures.features import PoseMode, extract_pose
from gesturepc.gestures.matcher import StaticMatcher
from gesturepc.runtime.controller import RuntimeController
from gesturepc.runtime.live import LiveRouter
from gesturepc.storage.gestures import GestureStore
from gesturepc.storage.integrations import IntegrationStore
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.ui.desktop import DesktopTabs, _connect_live
from gesturepc.ui.gesture_manager import GestureManager
from gesturepc.ui.gesture_test import GestureTest
from gesturepc.ui.integration_editor import IntegrationEditor
from gesturepc.ui.monitor import LiveMonitor
from gesturepc.ui.workflow_editor import WorkflowEditor
from gesturepc.workflows.actions import Action, ActionKind
from gesturepc.workflows.runner import WorkflowRunner


def integration_control(editor, name):
    item = editor.quick.rootObject().findChild(QQuickItem, name)
    assert item is not None, name
    return item


def click_integration_control(editor, name):
    item = integration_control(editor, name)
    point = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
    QTest.mouseClick(editor.quick, Qt.MouseButton.LeftButton, pos=point)


def choose_first(editor, name):
    item = integration_control(editor, name)
    item.forceActiveFocus()
    QTest.keyClick(editor.quick, Qt.Key.Key_Down)


def test_live_routes_by_app_and_base_with_a_fresh_pose(tmp_path):
    database = tmp_path / "shared.sqlite"
    gestures, workflows = GestureStore(database), WorkflowStore(database)
    bindings = IntegrationStore(database)
    points = tuple((0.5 + index * 0.005, 0.2 + index * 0.012, 0.0) for index in range(21))
    pose = HandLandmarks("Left", 1.0, points, points)
    image = np.zeros((100, 160, 3), dtype=np.uint8)
    feature = extract_pose((pose,), PoseMode.LEFT, 160, 100)
    saved = gestures.create("Pose", PoseMode.LEFT, (feature,) * 3)
    base = workflows.create("Play", (Action(ActionKind.MEDIA_PLAY_PAUSE),))
    specific = workflows.create("Snap", (Action(ActionKind.SNAP_LEFT),))
    bindings.create((saved.id,), base.id)
    bindings.create((saved.id,), specific.id, "C:/editor.exe")
    now, executable = 0, "c:/editor.exe"
    calls = []

    with WorkflowRunner(calls.append) as runner:
        runtime = RuntimeController(runner)
        runtime.set_stop_available(True)
        router = LiveRouter(runtime, bindings, workflows, StaticMatcher(), lambda: executable, lambda: now)
        templates = gestures.list_all()
        runtime.enable_live()
        for now in range(0, 1_250_000_000, 250_000_000):
            run = router.process(PreviewFrame(CapturedFrame(now, image), (pose,), 0), templates)
        assert run is not None
        run.result(timeout=2)
        assert [action.kind for action in calls] == [ActionKind.SNAP_LEFT]
        now += 250_000_000
        assert router.process(PreviewFrame(CapturedFrame(now, image), (pose,), 0), templates) is None
        router.process(PreviewFrame(CapturedFrame(now, image), (), 0), templates)
        executable = "c:/player.exe"
        for now in range(now + 250_000_000, now + 1_500_000_000, 250_000_000):
            run = router.process(PreviewFrame(CapturedFrame(now, image), (pose,), 0), templates)
        assert run is not None
        run.result(timeout=2)
        assert [action.kind for action in calls] == [ActionKind.SNAP_LEFT, ActionKind.MEDIA_PLAY_PAUSE]


def test_site_change_restarts_hold_before_dispatch(tmp_path):
    database = tmp_path / "chrome.sqlite"
    gestures, workflows = GestureStore(database), WorkflowStore(database)
    bindings = IntegrationStore(database)
    points = tuple((0.5 + index * 0.005, 0.2 + index * 0.012, 0.0) for index in range(21))
    pose = HandLandmarks("Left", 1.0, points, points)
    feature = extract_pose((pose,), PoseMode.LEFT, 160, 100)
    saved = gestures.create("Pose", PoseMode.LEFT, (feature,) * 3)
    base = workflows.create("Play", (Action(ActionKind.MEDIA_PLAY_PAUSE),))
    specific = workflows.create("Snap", (Action(ActionKind.SNAP_LEFT),))
    bindings.create((saved.id,), base.id, hostname="one.example")
    bindings.create((saved.id,), specific.id, hostname="two.example")
    now, host = 0, "one.example"
    calls = []
    image = np.zeros((100, 160, 3), dtype=np.uint8)
    with WorkflowRunner(calls.append) as runner:
        runtime = RuntimeController(runner)
        runtime.set_stop_available(True)
        runtime.enable_live()
        router = LiveRouter(runtime, bindings, workflows, StaticMatcher(), lambda: "c:/chrome.exe", lambda: now, chrome_site=lambda: host)
        recorded = gestures.list_all()
        for now in range(0, 1_000_000_000, 250_000_000):
            assert router.process(PreviewFrame(CapturedFrame(now, image), (pose,), 0), recorded) is None
        host = "two.example"
        for now in range(1_000_000_000, 2_000_000_000, 250_000_000):
            assert router.process(PreviewFrame(CapturedFrame(now, image), (pose,), 0), recorded) is None
        now = 2_000_000_000
        result = router.process(PreviewFrame(CapturedFrame(now, image), (pose,), 0), recorded)
        assert result is not None
        result.result(timeout=2)
        assert calls == [Action(ActionKind.SNAP_LEFT)]


def test_five_tabs_save_a_binding_and_safe_view_never_dispatches(tmp_path):
    app = QApplication.instance() or QApplication(["gesturepc-test", "-platform", "offscreen"])
    database = tmp_path / "shared.sqlite"
    gestures, workflows = GestureStore(database), WorkflowStore(database)
    bindings = IntegrationStore(database)
    points = tuple((0.3 + index * 0.005, 0.2 + index * 0.012, 0.0) for index in range(21))
    pose = HandLandmarks("Left", 1.0, points, points)
    image = np.zeros((100, 160, 3), dtype=np.uint8)
    feature = extract_pose((pose,), PoseMode.LEFT, 160, 100)
    saved = gestures.create("Pose", PoseMode.LEFT, (feature,) * 3)
    workflows.create("Play", (Action(ActionKind.MEDIA_PLAY_PAUSE),))
    calls = []
    with WorkflowRunner(calls.append) as runner:
        runtime = RuntimeController(runner)
        runtime.set_stop_available(True)
        monitor = LiveMonitor(lambda: None)
        manager = GestureManager(monitor, gestures)
        matcher = StaticMatcher()
        safe = GestureTest(monitor, gestures, matcher)
        editor = WorkflowEditor(workflows, runtime)
        integrations = IntegrationEditor(bindings, gestures, workflows)
        tabs = DesktopTabs(monitor, manager, safe, editor, runtime, integrations)
        now = 0
        _connect_live(tabs, manager, gestures, runtime, LiveRouter(
            runtime, bindings, workflows, matcher, lambda: "C:/chrome.exe", lambda: now, chrome_site=lambda: "example.com",
        ), editor)
        tabs.resize(970, 740)
        tabs.show()
        app.processEvents()
        assert [tabs.tabText(index) for index in range(tabs.count())] == [
            "Live Monitor", "Gesture Registration", "Gesture Testing", "Workflow Editor", "Integrations",
        ]
        tabs.setCurrentWidget(integrations)
        app.processEvents()
        choose_first(integrations, "singleGesturePicker")
        choose_first(integrations, "bindingWorkflowPicker")
        click_integration_control(integrations, "saveIntegration")
        assert bindings.resolve((saved.id,), None) is not None
        tabs.setCurrentWidget(monitor)
        monitor.presentation.toggleLive()
        assert runtime.armed
        tabs.setCurrentWidget(safe)
        assert not runtime.armed
        for now in range(0, 2_000_000_000, 250_000_000):
            monitor.preview_received.emit(PreviewFrame(CapturedFrame(now, image), (pose,), 0))
        assert safe.readings["candidates"][0]["score"] == "100%"
        assert calls == []

        tabs.setCurrentWidget(monitor)
        monitor.preview_received.emit(PreviewFrame(CapturedFrame(now, image), (pose,), 0))
        state = monitor.presentation.state
        assert state["gesture"] == "Pose"
        assert state["application"] == "Google Chrome"
        assert state["contextDetail"] == "example.com"
        assert state["workflow"] == "No workflow yet"
        monitor.presentation.toggleLive()
        for now in range(now + 250_000_000, now + 1_500_000_000, 250_000_000):
            monitor.preview_received.emit(PreviewFrame(CapturedFrame(now, image), (pose,), 0))
        assert state["workflow"] == "Play"
        assert state["workflowDetail"] == "Running"
        for _ in range(20):
            if state["workflowDetail"] == "Completed":
                break
            QTest.qWait(25)
        assert state["workflowDetail"] == "Completed"
        assert state["events"][0]["text"] == "Play completed"
        assert calls == [Action(ActionKind.MEDIA_PLAY_PAUSE)]
        tabs.setCurrentWidget(editor)
        editor.selectWorkflow(workflows.list_all()[0].id)
        editor.runSaved()
        assert not runtime.armed
        assert state["workflowDetail"] == "Running"
        assert state["events"][0]["text"] == "Play started"
        assert tabs.close()


def test_qml_form_links_a_pair_and_one_saved_two_hand_pose_to_contexts(tmp_path, monkeypatch):
    from gesturepc.ui import integration_editor

    app = QApplication.instance() or QApplication(["gesturepc-test", "-platform", "offscreen"])
    database = tmp_path / "integration-studio.sqlite"
    gestures, workflows = GestureStore(database), WorkflowStore(database)
    bindings = IntegrationStore(database)
    points = tuple((0.3 + index * 0.005, 0.2 + index * 0.012, 0.0) for index in range(21))
    right_points = tuple((x + 0.45, y, z) for x, y, z in points)
    left_hand = HandLandmarks("Left", 1.0, points, points)
    right_hand = HandLandmarks("Right", 1.0, right_points, right_points)

    def save_pose(mode, name, hands):
        feature = extract_pose(hands, mode, 160, 100)
        return gestures.create(name, mode, (feature,) * 3)

    right = save_pose(PoseMode.RIGHT, "Right pinch", (right_hand,))
    left = save_pose(PoseMode.LEFT, "Left fist", (left_hand,))
    combined = save_pose(PoseMode.BOTH, "Heart", (left_hand, right_hand))
    music = workflows.create("Play music", (Action(ActionKind.MEDIA_PLAY_PAUSE),))
    browser = workflows.create("Snap Chrome", (Action(ActionKind.SNAP_RIGHT),))
    editor = IntegrationEditor(bindings, gestures, workflows)
    editor.resize(970, 680)
    editor.show()
    app.processEvents()

    def click(name):
        click_integration_control(editor, name)
        app.processEvents()

    def text(name, value):
        assert integration_control(editor, name).setProperty("text", value)

    save = integration_control(editor, "saveIntegration")
    assert not save.isEnabled()
    click("pairTrigger")
    assert [entry["key"] for entry in editor.choices["left"]] == [left.id]
    assert [entry["key"] for entry in editor.choices["right"]] == [right.id]
    choose_first(editor, "leftGesturePicker")
    choose_first(editor, "rightGesturePicker")
    choose_first(editor, "bindingWorkflowPicker")
    assert save.isEnabled()
    click("saveIntegration")
    pair = (left.id, right.id)
    assert bindings.resolve(pair, None).workflow_id == music.id
    assert editor.bindings[0]["trigger"] == "Left fist + Right pinch"

    click("appContext")
    text("applicationPath", "chrome.exe")
    click("saveIntegration")
    assert editor.status["tone"] == "error"
    assert len(bindings.list_all()) == 1
    chrome = "C:/Apps/Chrome.exe"
    monkeypatch.setattr(integration_editor.QFileDialog, "getOpenFileName", lambda *args: (chrome, ""))
    click("browseApplication")
    assert integration_control(editor, "applicationPath").property("text") == chrome
    choose_first(editor, "bindingWorkflowPicker")
    click("saveIntegration")
    assert bindings.resolve(pair, chrome).workflow_id == browser.id

    click("siteContext")
    click("saveIntegration")
    assert editor.status["tone"] == "error"
    text("chromeHostname", "https://example.com/path")
    click("saveIntegration")
    assert "hostname" in editor.status["message"]
    assert len(bindings.list_all()) == 2
    integration_control(editor, "bindingWorkflowPicker").forceActiveFocus()
    QTest.keyClick(editor.quick, Qt.Key.Key_Up)
    text("chromeHostname", "Example.COM.")
    click("saveIntegration")
    assert bindings.resolve(pair, chrome, "example.com").workflow_id == music.id
    assert bindings.resolve(pair, chrome, "other.example").workflow_id == browser.id
    assert bindings.resolve(pair, "C:/Apps/Editor.exe").workflow_id == music.id
    click("saveIntegration")
    assert "already uses this gesture and context" in editor.status["message"]
    assert len(editor.bindings) == 3

    click("singleTrigger")
    single_picker = integration_control(editor, "singleGesturePicker")
    single_picker.forceActiveFocus()
    QTest.keyClick(editor.quick, Qt.Key.Key_End)
    assert single_picker.property("currentValue") == combined.id
    gestures.rename(combined.id, "Two-hand heart")
    workflows.update(music.id, "Toggle music", music.actions)
    editor.reload()
    assert single_picker.property("currentValue") == combined.id
    assert integration_control(editor, "bindingWorkflowPicker").property("currentText") == "Toggle music"
    click("baseContext")
    click("saveIntegration")
    assert bindings.resolve((combined.id,), None).workflow_id == music.id
    assert editor.bindings[-1]["trigger"] == "Two-hand heart"
    assert editor.bindings[-1]["workflow"] == "Toggle music"
    assert editor.close()
