import pytest

from ambient.desktop.mapping import Fixation, GazeMap, Screen
from ambient.desktop.tracking import CHECKS, NINE


def test_offscreen_checks_survive_save(tmp_path):
    from ambient.desktop.preferences import load_map, store_map

    screen = Screen("DP-1", 0, 0, 1920, 1080)

    def samples(points):
        return [
            Fixation(screen, u, v, (20 * u, 20 * v, 0.2 * u, 0.2 * v, *([0.1] * 9)))
            for u, v in points
        ]

    model = GazeMap.fit(samples(NINE))
    model.intercept[0] += screen.width
    validated = model.validate(samples(CHECKS))
    path = tmp_path / "map.json"
    store_map(path, validated)
    assert load_map(path, [screen]).checks[screen.name].hits == 0


def synthetic_tracker(*screens, smoothing_ms=140):
    from types import SimpleNamespace

    from ambient.desktop.mapping import Accuracy
    from ambient.desktop.tracking import Tracker
    from ambient.settings import Gaze

    model = SimpleNamespace(
        estimate=lambda xy: xy,
        in_range=lambda xy: True,
        checks={s.name: Accuracy(14, 25, 5, 5, 24, 18, 18) for s in screens},
    )
    return Tracker(screens, model, Gaze(), smoothing_ms=smoothing_ms)


def test_fixation_jitter_and_real_jump():
    import numpy as np

    screen = Screen("wide", 0, 0, 3440, 1440)
    tracker = synthetic_tracker(screen)
    rng = np.random.default_rng(43)
    raw = rng.normal(1000, 12, (100, 2))
    points = [tracker.push(i * 50, xy) for i, xy in enumerate(raw)]
    xy = np.array([(p.x, p.y) for p in points])
    assert np.std(xy[10:], axis=0).max() < 5
    assert np.percentile(np.linalg.norm(np.diff(xy, axis=0), axis=1), 95) < 5
    assert sum(p.ready for p in points) > 88
    spike = tracker.push(5000, (1900, 500))
    assert not spike.ready and spike.x == points[-1].x
    assert abs(tracker.push(5050, (1000, 1000)).x - 1000) < 12
    assert not tracker.push(5100, (2700, 500)).ready
    landing = tracker.push(5150, (2700, 500))
    assert landing.x == 2700 and not landing.ready
    for t in range(5200, 5351, 50):
        landing = tracker.push(t, (2700, 500))
    assert landing.ready
    assert tracker.push(5400, None, "Blink") is None
    assert not tracker.push(5450, (2700, 500)).ready


def test_shared_edge_hysteresis_outer_pixels_and_gaps():
    left = Screen("left", -1080, -300, 1080, 1920)
    right = Screen("wide", 0, 0, 3440, 1440)
    tracker = synthetic_tracker(left, right)
    for t in range(0, 400, 50):
        point = tracker.push(t, (-6, 200))
    assert not point.ready
    for t in range(400, 1000, 50):
        point = tracker.push(t, (6 if t % 100 == 0 else -6, 200))
        assert point.screen == left and not point.ready
    for t in range(1000, 1100, 50):
        point = tracker.push(t, (10, 200))
        assert point.screen == left and not point.ready
    for t in range(1100, 1400, 50):
        point = tracker.push(t, (150, 200))
    assert point.screen == right and point.ready
    assert not tracker.push(1400, (8, -100)).ready
    assert tracker.push(1450, (8, -100)) is None
    for t in range(1500, 1900, 50):
        point = tracker.push(t, (3439.9, 1439.8))
    assert point.ready and (round(point.x), round(point.y)) == (3439, 1439)
    tracker.expire(2200)
    assert tracker.point is None


def test_smoothing_cannot_settle_on_oscillating_raw_input():
    tracker = synthetic_tracker(Screen("center", 0, 0, 800, 600), smoothing_ms=400)
    for t in range(0, 2000, 50):
        assert not tracker.push(t, (400 + (49 if t % 100 else -49), 300)).ready


def test_small_consistent_moves_converge_and_larger_ones_restart_dwell():
    tracker = synthetic_tracker(Screen("laptop", 0, 0, 1366, 768))
    for t in range(0, 500, 50):
        assert tracker.push(t, (500, 300))
    # A deliberate correction inside the noise threshold still takes effect.
    for t in range(500, 751, 50):
        point = tracker.push(t, (515, 300))
    assert point.ready and abs(point.x - 515) < 1
    for t in range(800, 1050, 50):
        assert not tracker.push(t, (555, 300)).ready
    assert tracker.push(1050, (555, 300)).ready


def test_raw_uncertainty_at_a_stacked_seam_invalidates_smoothed_fixation():
    top = Screen("top", 0, -900, 1600, 900)
    bottom = Screen("bottom", 0, 0, 1600, 900)
    tracker = synthetic_tracker(top, bottom)
    for t in range(0, 500, 50):
        point = tracker.push(t, (300, -27))
    assert point.ready
    point = tracker.push(500, (300, -4))
    assert point.screen == top and point.y < -18 and not point.trusted
    for t in range(550, 850, 50):
        point = tracker.push(t, (300, 2))
        assert point.screen == top and not point.ready
    for t in range(850, 1200, 50):
        point = tracker.push(t, (300, 120))
    assert point.screen == bottom and point.ready


def test_small_scale_fixation_noise_and_neighboring_targets_across_frame_rates():
    import numpy as np

    screen = Screen("wide", 0, 0, 3440, 1440)
    for fps, max_step in ((10, 2.5), (20, 1.4), (30, 0.9)):
        tracker = synthetic_tracker(screen)
        raw = np.random.default_rng(43).normal(1000, 12, (500, 2))
        points = [tracker.push(round(i * 1000 / fps), p) for i, p in enumerate(raw)]
        held = np.array([(p.x, p.y) for p in points[fps:]])
        steps = np.linalg.norm(np.diff(held, axis=0), axis=1)
        assert np.percentile(steps, 95) < max_step
        assert np.std(held, axis=0).max() < 3.5
        assert np.mean([p.ready for p in points[fps:]]) > 0.96

        # No dead zone, even immediately after a long, noisy hold.
        for x in (1015, 1007, 1008):
            for _ in range(round(0.5 * fps)):
                p = tracker.push(tracker.point.ms + round(1000 / fps), (x, 1000))
            assert p.ready and np.hypot(p.x - x, p.y - 1000) < 1


def test_one_bad_iris_sample_does_not_shift_the_fixation_or_survive_loss():
    t = synthetic_tracker(Screen("desk", 0, 0, 1920, 1080))
    for ms in range(0, 750, 50):
        xy = (446, 304) if ms == 500 else (400, 300)
        p = t.push(ms, xy)
        assert (p.x, p.y) == (400, 300)
        if ms == 500:
            assert not p.ready
    t.push(750, None, "Blink")
    after = t.push(800, (407, 303))
    assert (after.x, after.y) == (407, 303) and not after.ready


@pytest.mark.parametrize("fps", [10, 20, 30])
def test_slow_gaze_sweep_tracks_irregular_samples_without_predicting_ahead(fps):
    tracker = synthetic_tracker(Screen("desk", 0, 0, 1920, 1080))
    stamp = 0
    for i in range(fps):
        stamp += round(1000 / fps)
        tracker.push(stamp, (600, 480))
    start = stamp
    for i in range(fps):
        stamp += round(1000 / fps) + (3 if i % 2 == 0 else -3)
        x = 600 + 0.1 * (stamp - start)
        point = tracker.push(stamp, (x, 480))
        assert point.x <= x and point.y == 480
        if i >= 5:
            assert x - point.x < 5 + 80 / fps
