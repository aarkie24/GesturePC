from unittest.mock import Mock

import numpy as np

from gesturepc.camera.pipeline import CapturedFrame, HandLandmarks, PreviewFrame
from gesturepc.gestures.features import PoseMode
from gesturepc.gestures.matcher import PoseMatch
from gesturepc.gestures.registration import GestureTemplate
from gesturepc.runtime.controller import RuntimeController
from gesturepc.runtime.cursor import CursorController, CursorSettings
from gesturepc.runtime.live import LiveRouter
from gesturepc.workflows.runner import WorkflowRunner


def hand(side, x=0.5, y=0.5):
    return HandLandmarks(side, 1.0, ((x, y, 0.0),) * 21, ())


def match(key, side):
    return PoseMatch(GestureTemplate(key, str(key), side, (np.zeros(side.feature_size),) * 3), 1.0)


def test_cursor_toggle_click_rearm_and_tracking_loss_with_free_hand():
    now = 0
    pointer = Mock()
    with WorkflowRunner(Mock()) as runner:
        runtime = RuntimeController(runner)
        runtime.set_stop_available(True)
        runtime.enable_live()
        cursor = CursorController(pointer, runtime.pointer_action, lambda: now)
        cursor.configure(CursorSettings(1, 2, PoseMode.RIGHT))
        toggle, click, free = match(1, PoseMode.RIGHT), match(2, PoseMode.RIGHT), match(3, PoseMode.LEFT)

        assert cursor.update((hand("Right"), hand("Left")), (toggle, free)) == (free,)
        now = 1_000_000_000
        assert cursor.update((hand("Right"), hand("Left")), (toggle, free)) == (free,)
        assert cursor.active
        pointer.move.assert_called_once_with(0.5, 0.5)
        pointer.click.assert_not_called()
        now = 1_200_000_000
        cursor.update((hand("Right"), hand("Left")), (click, free))
        pointer.click.assert_called_once()
        for now in (1_250_000_000, 1_700_000_000):
            cursor.update((hand("Right"), hand("Left")), (click, free))
        pointer.click.assert_called_once()

        moves = pointer.move.call_count
        assert cursor.update((hand("Left"),), (free,)) == (free,)
        assert cursor.paused and cursor.active
        assert pointer.move.call_count == moves
        for now in (2_000_000_000, 2_350_000_000):
            cursor.update((hand("Right", 0.4), hand("Left")), (click, free))
        assert not cursor.paused and cursor.active
        pointer.click.assert_called_once()

        cursor.update((hand("Right"),), ())
        now = 2_500_000_000
        cursor.update((hand("Right"),), (click,))
        assert pointer.click.call_count == 2
        runtime.emergency_stop()
        calls = len(pointer.mock_calls)
        router = LiveRouter(runtime, Mock(), Mock(), Mock(), Mock(), lambda: now, cursor=cursor)
        router.process(PreviewFrame(CapturedFrame(now, np.zeros((2, 2, 3), dtype=np.uint8)), (hand("Right"),), 0), ())
        assert not cursor.active
        assert len(pointer.mock_calls) == calls


def test_adaptive_filter_reduces_small_jitter_but_raw_mapping_reaches_edges():
    now = 0
    toggle = match(1, PoseMode.RIGHT)

    def dispatch(action):
        action()
        return True

    results = []
    for smooth in (False, True):
        mouse = Mock()
        cursor = CursorController(mouse, dispatch, lambda: now)
        cursor.configure(CursorSettings(1, None, PoseMode.RIGHT, smooth))
        cursor.update((hand("Right"),), (toggle,))
        now += 1_000_000_000
        cursor.update((hand("Right"),), (toggle,))
        now += 33_000_000
        cursor.update((hand("Right", 0.48),), ())
        results.append(mouse.move.call_args.args[0])
        if not smooth:
            cursor.update((hand("Right", 0.01, 1.0),), ())
            mouse.move.assert_called_with(1.0, 1.0)
    assert 0.5 < results[1] < results[0]
