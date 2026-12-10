"""Route a fresh, stable recognition to the applicable live workflow."""

from collections.abc import Callable
from concurrent.futures import Future
from time import monotonic_ns

from gesturepc.camera.pipeline import PreviewFrame
from gesturepc.gestures.arbitration import choose_trigger
from gesturepc.gestures.matcher import PoseMatch, StaticMatcher
from gesturepc.gestures.registration import GestureTemplate
from gesturepc.gestures.trigger import HoldTrigger, TriggerKey
from gesturepc.runtime.controller import RuntimeController
from gesturepc.runtime.cursor import CursorController
from gesturepc.storage.integrations import Integration, IntegrationStore, is_chrome
from gesturepc.storage.workflows import WorkflowStore
from gesturepc.workflows.runner import RunResult


MAX_FRAME_GAP_NS = 350_000_000


class LiveRouter:
    def __init__(
        self, runtime: RuntimeController, integrations: IntegrationStore, workflows: WorkflowStore,
        matcher: StaticMatcher, foreground: Callable[[], str | None], clock_ns: Callable[[], int] = monotonic_ns,
        *, cursor: CursorController | None = None, chrome_site: Callable[[], str | None] | None = None,
    ) -> None:
        self._runtime, self._integrations, self._workflows = runtime, integrations, workflows
        self._matcher, self._foreground, self._clock_ns = matcher, foreground, clock_ns
        self.cursor, self._chrome_site = cursor, chrome_site
        self._hold = HoldTrigger(clock_ns=clock_ns)
        self.last_workflow_name = ""
        self.reset()

    def reset(self) -> None:
        self._hold.reset()
        self._last_sample: int | None = None
        self._needs_release = False
        self._context: tuple[str | None, str | None] | None = None
        if self.cursor is not None:
            self.cursor.reset()

    def tick(self) -> None:
        if not self._runtime.armed:
            self.reset()
        elif self.cursor is not None and self._last_sample is not None and self._clock_ns() - self._last_sample > MAX_FRAME_GAP_NS:
            self.cursor.pause()

    def recognize(self, preview: PreviewFrame, templates: tuple[GestureTemplate, ...]) -> tuple[PoseMatch, ...]:
        image = preview.captured.bgr
        if image is None:
            return ()
        height, width = image.shape[:2]
        return self._matcher.recognize(preview.hands, width, height, templates)

    def foreground_context(self) -> tuple[str | None, str | None]:
        app = self._foreground()
        site = self._chrome_site() if self._chrome_site is not None and is_chrome(app) else None
        return app, site

    def process(
        self, preview: PreviewFrame, templates: tuple[GestureTemplate, ...], *, matches: tuple[PoseMatch, ...] | None = None,
    ) -> Future[RunResult] | None:
        image = preview.captured.bgr
        stamp = preview.captured.timestamp_ns
        if not self._runtime.armed:
            self.reset()
            return None
        if image is None or self._clock_ns() - stamp > MAX_FRAME_GAP_NS:
            self._hold.reset()
            self._last_sample = None
            if self.cursor is not None:
                self.cursor.pause()
            return None
        if self._last_sample is not None and stamp - self._last_sample > MAX_FRAME_GAP_NS:
            self._hold.reset()
            if self.cursor is not None:
                self.cursor.pause()
        self._last_sample = stamp
        matches = self.recognize(preview, templates) if matches is None else matches
        if self.cursor is not None:
            matches = self.cursor.update(preview.hands, matches)
        if self._runtime.busy or self._needs_release:
            self._needs_release = any(match.rejection is None for match in matches)
            self._hold.reset()
            return None
        if not any(match.rejection is None for match in matches):
            self._hold.reset()
            return None

        app, site = self.foreground_context()
        context = app, site
        if context != self._context:
            self._hold.reset()
            self._context = context
        resolved: dict[TriggerKey, Integration | None] = {}

        def has_binding(trigger: TriggerKey) -> bool:
            resolved[trigger] = self._integrations.resolve(trigger, app, site)
            return resolved[trigger] is not None

        fired = self._hold.update(choose_trigger(matches, has_binding))
        binding = resolved.get(fired) if fired is not None else None
        if binding is None:
            return None
        self._needs_release = True
        workflow = self._workflows.get(binding.workflow_id)
        run = self._runtime.run_live(workflow)
        if run is not None:
            self.last_workflow_name = workflow.name
        return run
