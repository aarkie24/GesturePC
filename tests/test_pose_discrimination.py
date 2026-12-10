import numpy as np

from gesturepc.camera.pipeline import HandLandmarks
from gesturepc.gestures.features import PoseMode, extract_pose, similarity
from gesturepc.gestures.matcher import StaticMatcher
from gesturepc.gestures.registration import REGISTRATION_CUTOFF, validate_bursts
from gesturepc.storage.gestures import GestureStore


def hand(curl_degrees):
    points = [(0.49, 0.69, 0.0)]
    for index, x in enumerate((0.40, 0.44, 0.48, 0.52, 0.56)):
        joint = np.array((x, 0.46 + abs(index - 2) * 0.015, 0.0))
        points.append(tuple(joint))
        for segment in range(1, 4):
            angle = np.deg2rad(curl_degrees * (0.35 + 0.32 * segment))
            joint = joint + (0.002, -0.032 * np.cos(angle), -0.032 * np.sin(angle))
            points.append(tuple(joint))
    return HandLandmarks("Right", 0.95, tuple(points), tuple(points))


def test_preexisting_fist_does_not_block_open_palm_or_match_it(tmp_path):
    mode = PoseMode.RIGHT

    def feature(curl):
        return extract_pose((hand(curl),), mode, 640, 480)

    fist = feature(110)
    palm = feature(0)
    assert float(np.dot(fist, palm)) >= 0.90  # Reproduces the old false duplicate.
    assert similarity(fist, palm) < 0.90
    assert similarity(fist, feature(115)) >= REGISTRATION_CUTOFF
    assert similarity(palm, feature(5)) >= REGISTRATION_CUTOFF

    database = tmp_path / "poses.sqlite"
    original = GestureStore(database).create("Fist", mode, (fist, fist, fist))
    store = GestureStore(database)
    (unmatched,) = StaticMatcher().recognize((hand(0),), 640, 480, store.list_all())
    assert unmatched.rejection == "Below match threshold"

    samples = validate_bursts(mode, [[feature(curl)] * 3 for curl in (0, 3, 5)])
    added = store.create("Open palm", mode, samples)
    (open_match,) = StaticMatcher().recognize((hand(0),), 640, 480, store.list_all())
    (fist_match,) = StaticMatcher().recognize((hand(110),), 640, 480, store.list_all())
    assert open_match.gesture.id == added.id and open_match.rejection is None
    assert fist_match.gesture.id == original.id and fist_match.rejection is None
