import numpy as np
import pytest

from gesturepc.camera.pipeline import HandLandmarks
from gesturepc.gestures.features import PoseMode, extract_pose, similarity
from gesturepc.gestures.registration import validate_bursts


def hand(side, x, scale=1.0):
    points = tuple((x + scale * index * 0.003, 0.3 + scale * index * 0.006, 0.0) for index in range(21))
    return HandLandmarks(side, 0.9, points, points)


def test_single_hand_preserves_laterality_and_normalizes_translation_and_scale():
    first = extract_pose((hand("Left", 0.1),), PoseMode.LEFT, 640, 480)
    moved = extract_pose((hand("Left", 0.45, 1.7),), PoseMode.LEFT, 640, 480)
    assert first.shape == (63,)
    np.testing.assert_allclose(first, moved, atol=1e-12)
    with pytest.raises(ValueError, match="right hand"):
        extract_pose((hand("Left", 0.1),), PoseMode.RIGHT, 640, 480)


def test_two_hand_features_keep_relative_position_and_stable_order():
    left, right = hand("Left", 0.2), hand("Right", 0.3)
    first = extract_pose((left, right), PoseMode.BOTH, 640, 480)
    np.testing.assert_allclose(first, extract_pose((right, left), PoseMode.BOTH, 640, 480))
    far = extract_pose((left, hand("Right", 0.7)), PoseMode.BOTH, 640, 480)
    assert first.shape == (130,)
    assert similarity(first, far) < 0.95


def test_invalid_or_ambiguous_hands_are_rejected():
    missing = HandLandmarks("Left", 0.9, (), ())
    with pytest.raises(ValueError, match="21 finite landmarks"):
        extract_pose((missing,), PoseMode.LEFT, 640, 480)
    with pytest.raises(ValueError, match="exactly one left hand"):
        extract_pose((hand("Left", 0.2), hand("Left", 0.3)), PoseMode.LEFT, 640, 480)


def test_registration_checks_every_pair_and_accepts_the_inclusive_boundary():
    reference = np.zeros(63)
    reference[0] = 1
    boundary = reference * 0.95
    boundary[1] = np.sqrt(1 - 0.95 ** 2)
    valid = lambda vector: [vector] * 3
    assert len(validate_bursts(PoseMode.LEFT, [valid(reference), valid(reference), valid(boundary)])) == 3
    opposite = boundary.copy()
    opposite[1] *= -1
    with pytest.raises(ValueError, match="95% pairwise"):
        validate_bursts(PoseMode.LEFT, [valid(reference), valid(boundary), valid(opposite)])


def test_registration_skips_invalid_frames_and_rejects_incomplete_bursts():
    good = np.ones(63)
    bad = np.full(63, np.nan)
    assert len(validate_bursts(PoseMode.LEFT, [[good, bad, good, good]] * 3)) == 3
    with pytest.raises(ValueError, match="too few valid frames"):
        validate_bursts(PoseMode.LEFT, [[good, bad, good]] * 3)
