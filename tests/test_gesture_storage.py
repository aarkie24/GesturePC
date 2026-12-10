import numpy as np
import pytest

from gesturepc.gestures.features import PoseMode
from gesturepc.storage.gestures import DuplicateGestureError, GestureStore


def samples(index, adjacent_score=0.0):
    sample = np.zeros(63)
    sample[index] = np.sqrt(1 - adjacent_score ** 2)
    sample[(index + 1) % 63] = adjacent_score
    return sample, sample, sample


def test_gesture_reopens_and_renames_without_changing_template(tmp_path):
    path = tmp_path / "gesturepc.sqlite"
    original = GestureStore(path).create("Wave pose", PoseMode.LEFT, samples(3))
    reopened = GestureStore(path)
    renamed = reopened.rename(original.id, "Open hand")
    assert renamed.name == "Open hand"
    assert reopened.list_all()[0].id == original.id
    assert renamed.mode is PoseMode.LEFT
    np.testing.assert_allclose(renamed.samples, original.samples)


def test_duplicate_names_and_compatible_similar_templates_are_rejected(tmp_path):
    store = GestureStore(tmp_path / "gesturepc.sqlite")
    store.create("Saved", PoseMode.LEFT, samples(1))
    with pytest.raises(DuplicateGestureError, match="name"):
        store.create(" saved ", PoseMode.RIGHT, samples(1))
    with pytest.raises(DuplicateGestureError, match="too similar"):
        store.create("Similar", PoseMode.LEFT, samples(0, adjacent_score=0.91))

    store.create("Same shape, right hand", PoseMode.RIGHT, samples(1))
    store.create("Distinct", PoseMode.LEFT, samples(5))
    assert len(store.list_all()) == 3


def test_store_rejects_inconsistent_template_averages(tmp_path):
    store = GestureStore(tmp_path / "gesturepc.sqlite")
    first, second, third = (samples(index)[0] for index in range(3))
    with pytest.raises(ValueError, match="95% pairwise"):
        store.create("Inconsistent", PoseMode.LEFT, (first, second, third))
    assert store.list_all() == ()
