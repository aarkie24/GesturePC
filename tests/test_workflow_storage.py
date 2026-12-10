import pytest

from gesturepc.storage.workflows import DuplicateWorkflowError, WorkflowStore
from gesturepc.workflows.actions import Action, ActionKind


LEFT = Action(ActionKind.SNAP_LEFT)
RIGHT = Action(ActionKind.SNAP_RIGHT)
MEDIA = Action(ActionKind.MEDIA_PLAY_PAUSE)


def test_action_catalog_validates_type_and_fields():
    assert {kind.value for kind in ActionKind} == {"minimize_all", "snap_left", "snap_right", "media_play_pause", "open_chrome_url", "launch_app"}
    assert Action.from_fields("snap_left", {}) == LEFT
    with pytest.raises(ValueError):
        Action.from_fields("unknown")
    with pytest.raises(ValueError, match="does not accept parameters"):
        Action.from_fields("snap_left", {"x": 12})


def test_round_trip_preserves_step_order_and_updates(tmp_path):
    path = tmp_path / "gesturepc.sqlite"
    store = WorkflowStore(path)
    first = store.create(" Arrange ", (LEFT, RIGHT))
    reverse = store.create("Reverse", (RIGHT, LEFT))
    reopened = WorkflowStore(path)
    assert reopened.list_all() == (first, reverse)
    assert reopened.get(first.id).actions == (LEFT, RIGHT)
    edited = reopened.update(first.id, "Arrange and play", (LEFT, MEDIA, RIGHT))
    assert store.get(first.id) == edited


def test_duplicate_name_and_sequence_are_rejected_atomically(tmp_path):
    store = WorkflowStore(tmp_path / "gesturepc.sqlite")
    first = store.create("Arrange", (LEFT, RIGHT))
    second = store.create("Media", (MEDIA,))

    with pytest.raises(DuplicateWorkflowError):
        store.create(" arrange ", (LEFT,))
    with pytest.raises(DuplicateWorkflowError):
        store.create("Different name", (Action.from_fields("snap_left", {}), RIGHT))
    with pytest.raises(DuplicateWorkflowError):
        store.update(second.id, "Edited", first.actions)

    assert store.list_all() == (first, second)


def test_empty_workflows_and_missing_ids_fail(tmp_path):
    store = WorkflowStore(tmp_path / "gesturepc.sqlite")
    with pytest.raises(ValueError, match="Workflow name"):
        store.create(" ", (LEFT,))
    with pytest.raises(ValueError, match="at least one"):
        store.create("Empty", ())
    with pytest.raises(KeyError):
        store.update(99, "Missing", (LEFT,))
    with pytest.raises(KeyError):
        store.get(99)
