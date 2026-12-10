import numpy as np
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
        _connect_live(tabs, manager, gestures, runtime, LiveRouter(runtime, bindings, workflows, matcher, lambda: None, lambda: now))
        tabs.show()
        app.processEvents()
        assert [tabs.tabText(index) for index in range(tabs.count())] == [
            "Live Monitor", "Gesture Registration", "Gesture Testing", "Workflow Editor", "Integrations",
        ]
        tabs.setCurrentWidget(integrations)
        integrations.save.click()
        assert bindings.resolve((saved.id,), None) is not None
        tabs.setCurrentWidget(monitor)
        monitor.live_button.click()
        assert runtime.armed
        tabs.setCurrentWidget(safe)
        assert not runtime.armed
        for now in range(0, 2_000_000_000, 250_000_000):
            monitor.preview_received.emit(PreviewFrame(CapturedFrame(now, image), (pose,), 0))
        assert "100% similarity" in safe.result.text()
        assert calls == []
        assert tabs.close()
