"""Replay camera measurements and display ticks on independent clocks."""

import numpy as np
import pytest

from ambient.desktop.mapping import Screen
from ambient.desktop.reticle import Reticle
from tests.test_mapping import synthetic_tracker

DISPLAY = Screen("center", 0, 0, 3440, 1440)


def test_quieter_hold_does_not_modify_the_action_point_or_dwell():
    tracker = synthetic_tracker(DISPLAY)
    control = synthetic_tracker(DISPLAY)
    ring = Reticle()
    rng = np.random.default_rng(452)
    targets, positions = [], []
    for i in range(150):
        ms = i * 50
        raw = rng.normal((500, 580), 12)
        point = tracker.push(ms, raw)
        expected = control.push(ms, raw)
        for tick in (ms, ms + 16, ms + 33):
            xy = ring.position(tracker, tick)
            assert tracker.point == expected
            if point.ready:
                assert np.linalg.norm(np.subtract(xy, [point.x, point.y])) < 4
            targets.append((round(point.x), round(point.y)))
            positions.append(xy)

    def steps(path):
        return np.linalg.norm(np.diff(path[30:], axis=0), axis=1)

    assert steps(positions).std() < steps(targets).std() * 0.75
    assert np.percentile(steps(positions), 95) < np.percentile(steps(targets), 95)


def test_rejected_spike_stays_put_and_confirmed_jump_glides_without_overshoot():
    tracker = synthetic_tracker(DISPLAY)
    ring = Reticle()
    for t in range(0, 500, 50):
        tracker.push(t, (300, 800))
        assert ring.position(tracker, t) == (300, 800)
    for t, x in [(500, 1700), (550, 300), (600, 700)]:
        tracker.push(t, (x, 800))
        assert ring.position(tracker, t) == (300, 800)
        assert ring.position(tracker, t + 34) == (300, 800)
        assert not tracker.point.ready
    tracker.push(650, (700, 800))
    assert tracker.point.x == 700
    path = [ring.position(tracker, now)[0] for now in range(650, 850, 16)]
    assert 300 < path[0] < path[1] < path[2] < 700
    assert np.all(np.diff(path) >= 0) and path[-1] == 700
    assert not tracker.point.ready  # Display ticks never pay into a hold.


@pytest.mark.parametrize("fps", [10, 20, 30])
@pytest.mark.parametrize("speed", [0.48, 1.9])
def test_continuous_motion_interpolates_between_frames_and_brakes(fps, speed):
    tracker = synthetic_tracker(DISPLAY)
    ring = Reticle()
    positions = []
    for i in range(121):
        ms = round(1000 * i / 60)
        if i % (60 // fps) == 0:
            raw = 350 + min(1000, max(0, ms - 500)) * speed
            tracker.push(ms, (raw, 480))
        x, y = ring.position(tracker, ms)
        assert x <= raw + 16 and y == 480
        positions.append(x)
    # Even where the safety filter holds the old point for multiple frames,
    # the visual path should advance on the intermediate display ticks.
    steps = np.diff(positions[45:90])
    assert min(steps) > 0 and max(steps) < speed * 44
    assert positions[90] > raw - speed * 85
    assert positions[-1] == raw


def test_prediction_is_short_lived_confined_to_one_display_and_reset_on_loss():
    left = Screen("left", -1080, -300, 1080, 1920)
    tracker = synthetic_tracker(left, DISPLAY)
    ring = Reticle()
    for i in range(6):
        tracker.push(i * 50, (-252 + 50 * i, 80))
        ring.position(tracker, i * 50)
    assert ring.pursuit is not None
    path = [ring.position(tracker, ms)[0] for ms in range(266, 450, 16)]
    assert max(path) == -1 and abs(path[-1] - (-2)) <= 1
    tracker.push(450, (220, 80))
    assert ring.position(tracker, 450)[0] < 0
    assert ring.pursuit is None
    tracker.push(500, (220, 80))
    assert ring.position(tracker, 500) == (220, 80)
    tracker.push(850, (940, 850))
    assert ring.position(tracker, 850) == (940, 850)
    ring.clear()
    tracker.push(900, None, "Blink")
    tracker.push(950, (320, 450))
    assert ring.position(tracker, 950) == (320, 450)


def test_zero_smoothing_bypasses_animation():
    tracker = synthetic_tracker(DISPLAY, smoothing_ms=0)
    ring = Reticle()
    for t in range(0, 500, 50):
        point = tracker.push(t, (500 + t, 400))
        assert ring.position(tracker, t) == (point.x, point.y)
        assert ring.position(tracker, t + 25) == (point.x, point.y)
