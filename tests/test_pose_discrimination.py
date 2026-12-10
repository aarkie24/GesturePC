import numpy as np
import pytest

from gesturepc.camera.pipeline import HandLandmarks
from gesturepc.gestures.features import PoseMode, extract_pose, similarity
from gesturepc.gestures.matcher import StaticMatcher
from gesturepc.gestures.pose_distance import PoseGeometry, TIP_PAIRS, fingertip_spacing_varies, template_comparison
from gesturepc.gestures.registration import REGISTRATION_CUTOFF, average_burst, validate_bursts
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


def open_palm_and_ok(gap_fraction=0.18):
    points = np.array(hand(0).image_points)
    points[2:5, 0] -= np.arange(1, 4) * 0.017
    palm = tuple(map(tuple, points))
    midpoint = (points[4] + points[8]) / 2
    for middle, tip in ((3, 4), (7, 8)):
        points[tip] = (1 - gap_fraction) * midpoint + gap_fraction * points[tip]
        points[middle] = 0.45 * midpoint + 0.55 * points[middle]
    okay = tuple(map(tuple, points))
    return HandLandmarks("Right", 0.95, palm, palm), HandLandmarks("Right", 0.95, okay, okay)


def test_ok_is_unknown_until_saved_and_matches_neither_a_palm_nor_a_fist(tmp_path):
    mode = PoseMode.RIGHT
    palm, okay = open_palm_and_ok()
    _, okay_variant = open_palm_and_ok(0.24)

    def feature(pose):
        return extract_pose((pose,), mode, 640, 480)

    palm_shape, ok_shape = feature(palm), feature(okay)
    assert similarity(palm_shape, ok_shape) >= 0.92  # Old live matcher accepted this.
    assert PoseGeometry.from_feature(palm_shape).compare(PoseGeometry.from_feature(ok_shape)).spacing_conflict

    store = GestureStore(tmp_path / "poses.sqlite")
    saved_palm = store.create("Palm", mode, (palm_shape,) * 3)
    fist = hand(110)
    saved_fist = store.create("Fist", mode, (feature(fist),) * 3)
    matcher = StaticMatcher()
    (unregistered,) = matcher.recognize((okay,), 640, 480, store.list_all())
    assert unregistered.rejection is not None

    sample = validate_bursts(mode, [[ok_shape] * 3, [feature(okay_variant)] * 3, [ok_shape] * 3])
    saved_okay = store.create("OK", mode, sample)
    for pose, expected in ((okay, saved_okay), (okay_variant, saved_okay), (palm, saved_palm), (fist, saved_fist)):
        (result,) = matcher.recognize((pose,), 640, 480, store.list_all())
        assert result.rejection is None and result.gesture.id == expected.id


def test_registration_rejects_mixed_contact_and_one_noisy_template_cannot_support_a_match():
    mode = PoseMode.RIGHT
    palm, okay = open_palm_and_ok()
    palm_shape, ok_shape = (extract_pose((pose,), mode, 640, 480) for pose in (palm, okay))
    with pytest.raises(ValueError, match="Fingertip spacing changed"):
        average_burst(mode, [palm_shape, ok_shape, palm_shape])
    with pytest.raises(ValueError, match="Fingertip spacing differs between"):
        validate_bursts(mode, [[palm_shape] * 3, [ok_shape] * 3, [palm_shape] * 3])

    good = PoseGeometry.from_feature(ok_shape)
    noisy = PoseGeometry.from_feature(palm_shape)
    assert template_comparison(good, (good, noisy, noisy)).spacing_conflict
    assert not template_comparison(good, (good, good, noisy)).spacing_conflict


def test_every_fingertip_pair_has_the_same_spacing_rules():
    shape = extract_pose((hand(0),), PoseMode.RIGHT, 640, 480)
    observed = PoseGeometry.from_feature(shape)
    assert set(zip(*TIP_PAIRS)) == {(first, second) for first in range(5) for second in range(first + 1, 5)}
    assert observed.fingertip_gaps.shape == (1, 10)
    separated = PoseGeometry(shape, observed.bends, np.full((1, 10), 0.50))

    for pair in range(10):
        gaps = separated.fingertip_gaps.copy()
        gaps[0, pair] = 0.15
        nearby = PoseGeometry(shape, observed.bends, gaps)
        assert separated.compare(nearby).spacing_conflict
        assert fingertip_spacing_varies((separated, nearby))

        gaps[0, pair] = 0.34  # Uncertain spacing shouldn't cause a hard rejection.
        uncertain = PoseGeometry(shape, observed.bends, gaps)
        assert not separated.compare(uncertain).spacing_conflict


def test_registers_and_distinguishes_a_library_of_unnamed_static_poses(tmp_path):
    store = GestureStore(tmp_path / "library.sqlite")
    matcher = StaticMatcher()

    def pose(digits, curl, scale=1, shift=0):
        points = np.array(hand(0).image_points)
        bent = np.array(hand(curl).image_points)
        for digit in digits:
            points[1 + 4 * digit:5 + 4 * digit] = bent[1 + 4 * digit:5 + 4 * digit]
        positioned = (points - points[0]) * scale + points[0] + (shift, 0, 0)
        landmarks = tuple(map(tuple, positioned))
        return HandLandmarks("Right", 0.95, landmarks, landmarks)

    library = [(0,), (1,), (2,), (3,), (4,), (0, 3), (1, 4)]
    expected_ids = []
    for index, digits in enumerate(library):
        bursts = [[extract_pose((pose(digits, curl),), PoseMode.RIGHT, 640, 480)] * 3 for curl in (105, 110, 115)]
        validated = validate_bursts(PoseMode.RIGHT, bursts)
        expected_ids.append(store.create(f"Custom {index}", PoseMode.RIGHT, validated).id)

    saved = store.list_all()
    for digits, expected_id in zip(library, expected_ids):
        variation = pose(digits, 108, scale=1.09, shift=-0.07)
        (match,) = matcher.recognize((variation,), 640, 480, saved)
        assert match.gesture.id == expected_id and match.rejection is None
    for unregistered in ((), (0, 1, 2, 3, 4), (2, 4), (1, 2)):
        (match,) = matcher.recognize((pose(unregistered, 110),), 640, 480, saved)
        assert match.rejection is not None
