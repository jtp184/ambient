"""Device-free checks of the full guide, fit and independent accuracy trials."""

from dataclasses import replace

import numpy as np
import pytest

from ambient.desktop.mapping import PAIR_SPACING, GazeMap, Screen, held_out_errors
from ambient.desktop.tracking import CHECKS, EXTRA, NINE, Guide

SCREEN = Screen("main", 0, 0, 1920, 1080)
# User-relative turns, chin up/down and left/right tilts in camera coordinates.
MOVES = (
    (0, 0, 0),
    (6, 0, 0),
    (-6, 0, 0),
    (0, -6, 0),
    (0, 6, 0),
    (0, 0, 6),
    (0, 0, -6),
    (0, 0, 0),
)


def observation(x, y, move=(0, 0, 0)):
    # In this simulation the head follows the eyes partway across the desktop.
    # When the head turns at a fixed target, the eyes counter-rotate.
    dx, dy = (x - 960) / 60, (y - 540) / 60
    yaw, pitch, roll = -dx * 0.55 + move[0], dy * 0.45 + move[1], move[2]
    return (
        yaw,
        pitch,
        (-dx - yaw) * 0.009,
        (dy - pitch) * 0.006,
        0.5,
        0.5,
        0.12,
        roll,
        *([0.1] * 5),
    )


def sample(guide):
    s, u, v = guide.target
    return observation(*s.point(u, v), MOVES[guide.step.pose or 0])


def hold(guide, features=None):
    before = len(guide.samples)
    values = features if features is not None else sample(guide)
    for ms in range(guide.ready, guide.ready + 1001, 100):
        guide.push(ms, values)
    assert len(guide.samples) == before + 1, guide.hint


def finish(guide):
    while not guide.result:
        hold(guide)
    return guide.result


def test_new_maps_always_use_detailed_pass_and_legacy_maps_keep_five_checks():
    guide = Guide([SCREEN], 0)
    assert len(guide.targets) == 46
    assert guide.split == 33 and guide.hold_ms == 900
    model = finish(guide)
    model.checks[SCREEN.name] = replace(
        model.checks[SCREEN.name], pairs=0, shifts=0, landed=0
    )
    legacy = model.dump()
    for key in ("pairs", "shifts", "landed"):
        del legacy["checks"][SCREEN.name][key]
    loaded = GazeMap.load(legacy, [SCREEN])
    assert loaded.checks == model.checks
    recheck = Guide([SCREEN], 0, previous=loaded, check_only=True)
    assert len(recheck.targets) == 5
    assert finish(recheck).weights is loaded.weights
    recenter = Guide([SCREEN], 0, previous=loaded)
    assert recenter.split == 1 and len(recenter.targets) == 6
    assert finish(recenter).checks[SCREEN.name].pairs == 0


def test_long_hold_requires_fresh_stable_frames_and_restarts_after_loss():
    g = Guide([SCREEN], 0)
    start = g.ready
    f = sample(g)
    g.push(start - 1, f)
    assert not g.frames
    for ms in range(start, start + 601, 50):
        g.push(ms, f)
    assert not g.samples and 0 < g.progress < 1
    g.push(start + 650, None, "Blink")
    assert not g.progress and g.hint == "Blink"
    g.push(start + 600, f)
    assert not g.frames
    for ms in range(start + 700, start + 1601, 180):
        g.push(ms, f)
        g.push(ms, f)
    assert len(g.frames) == 6 and g.progress < 1
    # A camera gap clears history. A gradual turn during the new hold
    # can have a low median spread but is still moving at the end.
    for i in range(10):
        g.push(start + 2000 + i * 100, (f[0] + i * 0.4, *f[1:]))
    assert not g.samples and not g.progress and "still" in g.hint
    for i in range(10):
        g.push(start + 3000 + i * 100, f)
    assert len(g.samples) == 1 and len(g.samples[0].frames) == 10


@pytest.mark.parametrize("checking", [False, True])
def test_a_turn_between_neighbors_repeats_both_dots_in_the_same_phase(checking):
    guide = Guide([SCREEN], 0)
    while not (guide.checking == checking and guide.step.pair):
        hold(guide)
    start = guide.step
    model = guide.model
    count = len(guide.samples)
    hold(guide)
    _, u, v = guide.target
    turned = observation(*SCREEN.point(u, v), (5, 0, 0))
    for ms in range(guide.ready, guide.ready + 1000, 100):
        guide.push(ms, turned)
    assert guide.step == start and guide.checking == checking
    assert guide.model is model and "Repeat" in guide.hint
    assert len(guide.samples) == count and not guide.frames
    assert finish(guide).checks[SCREEN.name].landed == 4


def test_invalid_measurements_and_excessive_turns_cannot_fill_a_hold():
    guide = Guide([SCREEN], 0)
    while guide.step.pose != 1:
        hold(guide)
    for i, bad in enumerate(
        (
            (),
            (np.nan,) * 13,
            observation(960, 540, (16, 0, 0)),
            observation(960, 540, (5, 8, 0)),
            observation(960, 540, (-5, 0, 0)),
        )
    ):
        stamp = guide.ready + i * 200
        guide.push(stamp, sample(guide))
        assert guide.frames
        guide.push(stamp + 100, bad)
        assert not guide.frames and not guide.progress
    assert guide.step.pose == 1 and "other direction" in guide.hint


def test_head_instructions_enforce_relative_axis_direction_and_return():
    side = Screen("side", -1080, -400, 1080, 1920)
    g = Guide([side], 0)
    while g.step.pose is None:
        hold(g)
    assert len(g.samples) == len(NINE + EXTRA)
    neutral = sample(g)
    assert neutral[0] > 10  # This screen is off to one side.
    hold(g)
    for index in range(1, len(MOVES)):
        assert g.step.pose == index and g.target == (side, 0.5, 0.5)
        good = sample(g)
        wrong = MOVES[index - 1] if index == 7 else tuple(-v for v in MOVES[index])
        x, y = side.point(0.5, 0.5)
        for ms in range(g.ready, g.ready + 501, 100):
            g.push(ms, good)
        assert 0 < g.progress < 1
        for ms in range(g.ready + 600, g.ready + 1700, 100):
            g.push(ms, observation(x, y, wrong))
        assert not g.frames and not g.progress
        for ms in range(g.ready + 1700, g.ready + 2700, 100):
            g.push(ms, good)
    assert g.step.pair
    assert finish(g).checks[side.name].landed == 4


def test_skip_back_pause_and_reenter_training_preserve_boundaries():
    g = Guide([SCREEN], 0)
    while g.step.pose != 2:
        hold(g)
    count = len(g.samples)
    g.skip_poses(g.ready)
    assert len(g.samples) == count and g.step.pair
    g.back(g.ready)
    assert g.step.pose == 1
    g.skip_poses(g.ready)
    assert g.step.pair and len(g.samples) == count - 1
    g.push(g.ready, sample(g))
    g.toggle_pause(g.ready + 100)
    g.push(g.ready + 200, sample(g))
    assert g.paused and not g.frames
    g.toggle_pause(g.ready + 300)
    g.push(g.ready - 1, sample(g))
    assert not g.frames
    while not g.checking:
        hold(g)
    first = g.model
    assert first and g.target[1:] == CHECKS[0]
    g.back(g.ready)
    assert not g.checking and g.step.pair and g.model is None
    hold(g)
    assert g.model is not first and g.checking
    assert finish(g).checks[SCREEN.name].landed == 4


def test_detailed_pairs_and_independent_results_across_displays(tmp_path):
    from ambient.desktop.preferences import load_map, store_map

    screens = [
        Screen("left", -1080, -300, 1080, 1920),
        Screen("wide", 0, 0, 3440, 1440),
    ]
    g = Guide(screens, 0)
    assert not set(g.targets[: g.split]) & set(g.targets[g.split :])
    for steps in (g.steps[: g.split], g.steps[g.split :]):
        for s in screens:
            near = [p for p in steps if p.pair and p.target[0] == s]
            assert len(near) == 8
            directions = set()
            for a, b in zip(near[::2], near[1::2]):
                assert a.pair == b.pair
                delta = np.subtract(s.point(*b.target[1:]), s.point(*a.target[1:]))
                directions.add(tuple(np.round(delta).astype(int)))
            d = PAIR_SPACING
            assert directions == {(0, d), (0, -d), (d, 0), (-d, 0)}
    model = finish(g)
    for s in screens:
        assert len(g.report()[s.name]) == 5
        check = model.checks[s.name]
        assert check.hits == check.total == 5 and check.precise(s)
        assert check.pairs == check.shifts == check.landed == 4
    path = tmp_path / "personal.json"
    store_map(path, model)
    assert "frames" not in path.read_text() and "features" not in path.read_text()
    restored = load_map(path, screens)
    assert restored.checks == model.checks
    assert restored.targets == model.targets
    for change in ({"hit": False}, {"u": 1.01}, {"x": float("nan")}, {"other": 5}):
        damaged = model.dump()
        damaged["targets"]["left"][0].update(change)
        loaded = GazeMap.load(damaged, screens)
        assert loaded.checks == model.checks
        assert loaded.targets.keys() == model.targets.keys() - {"left"}
    for just_checks in (True, False):
        repeated = Guide(screens, 0, previous=restored, check_only=just_checks)
        assert len(repeated.steps) - repeated.split == 26
        assert not any(step.pose is not None for step in repeated.steps)
        fresh = finish(repeated)
        assert fresh.weights is restored.weights
        assert all(check.landed == 4 for check in fresh.checks.values())
    damaged = model.dump()
    damaged["checks"]["left"]["shifts"] = 5
    with pytest.raises(ValueError, match="accuracy"):
        GazeMap.load(damaged, screens)


def test_head_samples_teach_the_map_to_ignore_compensated_turns():
    g = Guide([SCREEN], 0)
    detailed = finish(g)
    baseline = GazeMap.fit(g.samples[: len(NINE + EXTRA)])
    target = (930, 640)
    shifted = observation(*target, (5, 0, 0))
    assert np.linalg.norm(baseline.estimate(shifted) - target) > PAIR_SPACING / 2
    assert np.linalg.norm(detailed.estimate(shifted) - target) < 5


@pytest.mark.parametrize("jitter", [0, 1])
def test_head_movements_alone_cannot_pass_as_following_the_dots(jitter):
    rng = np.random.default_rng(424)
    sigma = np.array([0.035, 0.035, 0.0004, 0.00025, *([0.0001] * 9)]) * jitter
    guide = Guide([SCREEN], 0)
    with pytest.raises(ValueError, match="hard to distinguish"):
        for step in guide.steps[: guide.split]:
            # Respond to every pose instruction, but always look at the center.
            center = observation(*SCREEN.point(0.5, 0.5), MOVES[step.pose or 0])
            for ms in range(guide.ready, guide.ready + 950, 50):
                guide.push(ms, center + rng.normal(0, sigma))
    assert guide.model is None


def test_live_filter_resolves_eye_only_switches_after_a_head_turn():
    from ambient.desktop.tracking import Tracker
    from ambient.settings import Gaze

    rng = np.random.default_rng(92)
    sigma = [0.03, 0.035, 0.0004, 0.00025, *([0.0001] * 9)]
    guide = Guide([SCREEN], 0)
    for _ in guide.steps:
        f = sample(guide)
        for ms in range(guide.ready, guide.ready + 950, 50):
            guide.push(ms, f + rng.normal(0, sigma))
    assert guide.result
    tracker = Tracker([SCREEN], guide.result, Gaze())
    # Hold yaw, pitch and roll fixed while moving between neighboring 44 px
    # and 24 px controls. Keep the real smoothing history across switches.
    now = 0
    for x, y in [(960, 540), (1012, 540), (1012, 508), (960, 508)]:
        dx, dy = (x - 960) / 60, (y - 540) / 60
        f = observation(x, y, (5 + dx * 0.55, -4 - dy * 0.45, 3))
        assert (f[0], f[1], f[7]) == pytest.approx((5, -4, 3))
        for _ in range(14):
            now += 50
            point = tracker.push(now, f + rng.normal(0, sigma))
        assert point.ready and point.precise
        assert np.hypot(point.x - x, point.y - y) < 12


def test_close_checks_detect_collapse_offset_and_drift_without_refitting():
    g = Guide([SCREEN], 0)
    original = finish(g)
    checks = g.samples[g.split :]
    for mode, expected in (("collapse", (0, 0)), ("offset", (4, 0)), ("drift", (0, 0))):
        trials = []
        for i, p in enumerate(checks):
            if not p.pair:
                trials.append(p)
                continue
            x, y = p.point
            if mode == "collapse":
                f = observation(*SCREEN.point(*p.pair))
                frames = (f,) * 10
            elif mode == "offset":
                f = observation(x + 60, y)
                frames = (f,) * 10
            else:
                f = p.features
                frames = (f,) * 5 + (observation(x + (-1) ** i * 60, y),) * 5
            trials.append(replace(p, features=f, frames=frames))
        result = original.validate(trials)
        assert result.weights is original.weights
        score = result.checks[SCREEN.name]
        assert score.precise(SCREEN) and score.hits == score.total == 5
        assert (score.shifts, score.landed) == expected
    # A perfect set of pairs cannot rescue an off-display single check.
    checks[0] = replace(checks[0], features=observation(-200, 200))
    score = original.validate(checks).checks[SCREEN.name]
    assert score.landed == 4 and not score.usable(SCREEN)


@pytest.mark.parametrize("sections", [1, 3])
def test_grouped_errors_match_explicit_ridge_refits(sections):
    rng = np.random.default_rng(18)
    x = rng.normal(size=(21 * sections, 7))
    y = rng.normal(size=(21 * sections, 2))
    pairs = np.array([[3, 4], [8, 9], [12, 13]])
    centered = x - x.mean(axis=0)
    inverse = np.linalg.solve(centered.T @ centered + 0.8 * np.eye(7), centered.T)
    residual = centered @ inverse @ y + y.mean(axis=0) - y
    actual = held_out_errors(centered, inverse, residual, pairs, sections)
    rows = np.arange(len(x)).reshape(21, sections)
    for targets in (*pairs, [0], [5], [15]):
        group = rows[targets].ravel()
        a, b = np.delete(x, group, axis=0), np.delete(y, group, axis=0)
        z = a - a.mean(axis=0)
        w = np.linalg.solve(z.T @ z + 0.8 * np.eye(7), z.T @ b)
        expected = (x[group] - a.mean(axis=0)) @ w + b.mean(axis=0) - y[group]
        np.testing.assert_allclose(actual[group], expected, atol=1e-10)


def test_guided_overlay_review_and_save(workspace, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from ambient.desktop import actuation, bridge
    from ambient.desktop.preferences import load_map
    from tests.qt_helpers import item, mock_calibration, overlay

    desk = workspace
    s = mock_calibration(desk)
    saved = desk.map_path.read_bytes()
    clock = 1000
    monkeypatch.setattr(bridge, "now_ms", lambda: clock)
    monkeypatch.setattr(actuation, "execute", lambda *_: pytest.fail("acted"))
    desk.session.enabled = True
    desk.devices.mic = "example mic"
    item(desk.window, "beginCalibration").click()
    QTest.qWait(40)
    assert desk.guide.detailed and not desk.devices.mic and not desk.session.enabled
    assert not desk.can_request
    board = overlay("guide-" + s.name)

    def key(code):
        QTest.keyClick(board, code)
        QTest.qWait(15)

    def dot():
        nonlocal clock
        guide = desk.guide
        before = len(guide.samples)
        f = sample(guide)
        for clock in range(guide.ready, guide.ready + 1000, 100):
            desk.frame(clock, f, "", None)
        assert len(guide.samples) == before + 1
        assert desk.guideState["number"] == before + 1
        assert desk.guideState["progress"] == 1.0
        assert desk.guideState["status"] == "hold"
        clock += bridge.CAPTURE_MS
        desk.pump()

    key(Qt.Key_P)
    assert desk.guide.paused and item(board, "pauseGuide").property("text") == "Resume"
    key(Qt.Key_P)
    assert not desk.guide.paused
    while desk.guide.step.pose != 1:
        dot()
    assert "left" in item(board, "poseInstruction").property("text")
    dot()
    assert "right" in item(board, "poseInstruction").property("text")
    while desk.guide.step.pose != 5:
        dot()
    clock = desk.guide.ready
    below = observation(*s.point(0.5, 0.5), (0, 0, 2))
    desk.frame(clock, below, "", None)
    assert item(board, "calibrationDot").property("status") == "adjust"
    assert "Tilt" in item(board, "poseHint").property("text")
    item(board, "confirmPose")
    key(Qt.Key_Return)
    assert desk.guide.manual
    for _ in range(10):
        clock += 100
        desk.frame(clock, below, "", None)
    assert desk.guide.step.pose == 6 and not desk.guide.manual
    clock += bridge.CAPTURE_MS
    desk.pump()
    item(board, "skipPoses")
    key(Qt.Key_Space)
    assert desk.guide.step.pair
    active = item(board, "calibrationDot")
    neighbor = item(board, "calibrationNeighbor")

    def center(obj):
        return obj.x() + obj.width() / 2, obj.y() + obj.height() / 2

    pos, other = center(active), center(neighbor)
    assert np.linalg.norm(np.subtract(pos, other)) == pytest.approx(PAIR_SPACING)
    dot()
    assert center(active) == pytest.approx(other)
    assert center(neighbor) == pytest.approx(pos)
    key(Qt.Key_Backspace)
    assert center(active) == pytest.approx(pos)
    while desk.guide:
        dot()
    QTest.qWait(40)
    assert (
        desk.proposal and not desk.can_request and desk.map_path.read_bytes() == saved
    )
    assert desk.state["reviewMode"] == "detailed"
    scores = item(desk.window, "gazeScores").property("cells").toVariant()
    assert scores[4:] == ["4/4", "4/4", "Pointer"]
    assert "52 px" in item(desk.window, "score-Shifts").property("hint")
    assert "26 px" in item(desk.window, "score-Both dots").property("hint")
    item(desk.window, "saveMap").click()
    assert desk.can_request and not desk.session.enabled
    assert load_map(desk.map_path, [s]).checks[s.name].landed == 4
    desk.navigate.emit("Calibration")
    QTest.qWait(30)
    item(desk.window, "beginCalibration").click()
    QTest.qWait(40)
    assert len(desk.guide.targets) == 46
    board = overlay("guide-" + s.name)
    key(Qt.Key_Escape)
    assert not desk.guide and desk.can_request and desk.accuracy()[0]["pairs"] == 4


def test_practice_only_lists_outcomes_that_occurred(workspace, monkeypatch):
    from PySide6.QtTest import QTest

    from ambient.desktop import bridge
    from tests.qt_helpers import item, mock_calibration

    desk = workspace
    screen = mock_calibration(desk)
    now = 10000
    monkeypatch.setattr(bridge, "now_ms", lambda: now)
    item(desk.window, "practice").click()
    QTest.qWait(35)
    for i in range(12):
        run = desk.practice
        desk.action("point" if i == 0 else "skip")
        now = run.feedback_until
        desk.pump()
    QTest.qWait(35)
    direct = item(desk.window, "outcomes-Direct").property("text")
    assert " ".join(direct.split()) == "Withheld 1 · Skipped 5"
    assert item(desk.window, "outcomes-Lens").property("text") == "Skipped 6"
    assert desk.rounds[screen.name][0]["rows"][0]["neighbor"] == 0


def test_shoulder_on_left_display_can_be_confirmed_without_faking_eye_data():
    left = Screen("left", -1080, -400, 1080, 1920)
    guide = Guide([left, SCREEN], 0)
    while guide.step.pose != 5:
        hold(guide)
    stamp = guide.ready
    near = observation(*left.point(0.5, 0.5), (0, 0, 2))
    for t in range(stamp, stamp + 3000, 100):
        guide.push(t, near)
    assert guide.status == "adjust" and 0 < guide.pose_progress < 1
    guide.confirm_pose(t + 230)
    assert not guide.manual and guide.status == "lost"
    stamp = t + 300
    for invalid in (None, (np.nan,) * 13):
        guide.push(stamp, near)
        guide.confirm_pose(stamp + 10)
        assert guide.manual
        guide.push(stamp + 100, near)
        assert guide.status == "hold"
        guide.push(stamp + 200, invalid)
        assert not guide.frames and not guide.manual and guide.status == "lost"
        stamp += 300
    guide.push(stamp, near)
    guide.confirm_pose(stamp + 20)
    guide.push(stamp + 5, near)
    assert not guide.frames
    for t in range(stamp + 100, stamp + 1000, 100):
        guide.push(t, near)
    assert guide.step.pose == 5
    guide.push(stamp + 1000, near)
    assert guide.step.pose == 6 and not guide.manual
    assert guide.samples[-1].features == near and len(guide.samples[-1].frames) == 10
    assert finish(guide).checks[left.name].precise(left)


def test_tilt_threshold_jitter_can_settle_but_an_unsteady_override_cannot():
    guide = Guide([SCREEN], 0)
    while guide.step.pose != 5:
        hold(guide)
    for i in range(10):
        angle = 3.6 if i % 2 == 0 else 3.3
        guide.push(guide.ready + 100 * i, observation(960, 540, (0, 0, angle)))
    assert guide.step.pose == 6
    guide.push(guide.ready, observation(960, 540))
    guide.confirm_pose(guide.ready)
    for i in range(10):
        guide.push(guide.ready + 100 * (i + 1), observation(960, 540, (0, 0, i)))
    assert guide.step.pose == 6 and not guide.manual and not guide.progress


@pytest.mark.parametrize("axis,offset,part", [(7, 5, "head"), (2, 0.085, "eyes")])
def test_moving_feedback_precedes_a_rejected_hold(axis, offset, part):
    guide = Guide([SCREEN], 0)
    f = list(sample(guide))
    for i in range(6):
        frame = f.copy()
        if i >= 3:
            frame[axis] += offset
        guide.push(guide.ready + 100 * i, frame)
    assert guide.status == "moving" and part in guide.hint and guide.progress < 1
    guide.push(guide.ready + 600, None, "Eyes closed")
    assert guide.status == "lost" and not guide.frames
    for i in range(10):
        guide.push(guide.ready + 700 + 100 * i, f)
    assert len(guide.samples) == 1


def test_queued_frames_cannot_skip_a_completed_hold_or_leak_into_retry(
    workspace, monkeypatch
):
    from PySide6.QtTest import QTest

    from ambient.desktop import bridge
    from tests.qt_helpers import item, mock_calibration, overlay

    d = workspace
    screen = mock_calibration(d)
    original = d.map_path.read_bytes()
    now = 1000
    monkeypatch.setattr(bridge, "now_ms", lambda: now)
    d.action("check")
    board = overlay("guide-" + screen.name)

    def capture():
        nonlocal now
        guide = d.guide
        first = d.guideState
        f = sample(guide)
        for now in range(guide.ready, guide.ready + 600, 100):
            d.frame(now, f, "", None)
        assert d.guideState["progress"] == 1
        assert d.guideState["number"] == first["number"]
        return first

    first = capture()
    now += bridge.CAPTURE_MS - 1
    d.frame(now, None, "Blink", None)
    d.pump()
    QTest.qWait(45)
    dot = item(board, "calibrationDot")
    assert dot.property("progress") == 1 and dot.property("status") == "hold"
    assert d.guideState["x"] == first["x"] and d.guideState["y"] == first["y"]
    assert not d.guide.frames and len(d.guide.samples) == 1
    d.action("back")
    assert not d.captured_dot and d.guideState["number"] == 1
    assert d.guideState["progress"] == 0
    capture()
    now += 3000
    d.pump()
    assert d.guideState["number"] == 2 and d.guide.ready > now
    d.frame(now, sample(d.guide), "", None)
    assert not d.guide.frames
    capture()
    d.action("cancel")
    assert d.tracker and not d.captured_dot and not d.guide
    d.action("check")
    assert d.guideState["number"] == 1 and d.guideState["progress"] == 0
    assert d.map_path.read_bytes() == original
