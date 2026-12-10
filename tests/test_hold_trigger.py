from gesturepc.gestures.trigger import HoldTrigger


def test_default_hold_fires_on_boundary_once_and_rearms_after_release():
    now = 0
    trigger = HoldTrigger(clock_ns=lambda: now)
    assert trigger.update((1,)) is None
    now = 999_999_999
    assert trigger.update((1,)) is None
    now = 1_000_000_000
    assert trigger.update((1,)) == (1,)
    now += 2_000_000_000
    assert trigger.update((1,)) is None
    assert trigger.update(None) is None
    assert trigger.update((1,)) is None
    now += 1_000_000_000
    assert trigger.update((1,)) == (1,)


def test_lost_or_changed_candidate_gets_fresh_configurable_hold():
    now = 0
    trigger = HoldTrigger(hold_ns=100, clock_ns=lambda: now)
    assert trigger.update((1,)) is None
    now = 99
    assert trigger.update(None) is None
    assert trigger.update((1,)) is None
    now = 150
    assert trigger.update((1,)) is None
    assert trigger.update((1, 2)) is None
    now = 250
    assert trigger.update((1, 2)) == (1, 2)
