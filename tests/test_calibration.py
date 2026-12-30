"""Device-free checks of the full guide, fit and independent accuracy trials."""

from dataclasses import replace

import numpy as np
import pytest

from ambient.desktop.mapping import PAIR_SPACING, GazeMap, Screen, held_out_errors
from ambient.desktop.tracking import CHECKS, NINE, Guide

SCREEN = Screen("main", 0, 0, 1920, 1080)
# User-relative turns, chin up/down and left/right tilts in camera coordinates.
MOVES = (
    (0, 0, 0),
    (6, 0, 0),
    (-6, 0, 0),
    (0, -6, 0),
    (0, 6, 0),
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


def test_one_sweep_keeps_all_pair_directions_and_legacy_maps_keep_five_checks():
    guide = Guide([SCREEN], 0)
    assert len(guide.targets) == 22 and guide.hold_ms == 600
    model = finish(guide)
    fit, checks = guide.measurements()
    assert len(fit) == 13 and len({p.point for p in checks}) == 9
    assert {p.point for p in fit}.isdisjoint(p.point for p in checks)
    assert model.checks[SCREEN.name].landed == 4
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
    assert len(recenter.targets) == 6
    assert finish(recenter).checks[SCREEN.name].pairs == 0


def test_hold_requires_fresh_stable_frames_and_restarts_after_loss():
    g = Guide([SCREEN], 0)
    start = g.ready
    f = sample(g)
    g.push(start - 1, f)
    assert not g.frames
    for ms in range(start, start + 551, 50):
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
    for i in range(9):
        g.push(start + 2000 + i * 100, (f[0] + i * 0.45, *f[1:]))
    assert not g.samples and not g.progress and "still" in g.hint
    for i in range(10):
        g.push(start + 3000 + i * 100, f)
    assert len(g.samples) == 1 and len(g.samples[0].frames) == 9


@pytest.mark.parametrize("checking", [False, True])
def test_a_turn_between_neighbors_repeats_both_dots_in_the_same_phase(checking):
    model = finish(Guide([SCREEN], 0)) if checking else None
    guide = Guide([SCREEN], 0, previous=model, check_only=checking)
    while not guide.step.pair:
        hold(guide)
    start = guide.step
    model = guide.model
    count = len(guide.samples)
    hold(guide)
    _, u, v = guide.target
    turned = observation(*SCREEN.point(u, v), (5, 0, 0))
    for ms in range(guide.ready, guide.ready + 1000, 100):
        guide.push(ms, turned)
    assert guide.step == start and guide.check_only == checking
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
    assert len(g.samples) == 1
    assert g.samples[0].features[0] > 10  # This screen is off to one side.
    for index in range(1, len(MOVES)):
        assert g.step.pose == index and g.target == (side, 0.5, 0.5)
        good = sample(g)
        wrong = tuple(-v for v in MOVES[index])
        x, y = side.point(0.5, 0.5)
        for ms in range(g.ready, g.ready + 501, 100):
            g.push(ms, good)
        assert 0 < g.progress < 1
        for ms in range(g.ready + 600, g.ready + 1700, 100):
            g.push(ms, observation(x, y, wrong))
        assert not g.frames and not g.progress
        for ms in range(g.ready + 1700, g.ready + 2700, 100):
            g.push(ms, good)
    assert g.step.pose is None and "Return" in g.instruction
    assert finish(g).checks[side.name].landed == 4


def test_skip_back_pause_and_reenter_training_preserve_boundaries():
    g = Guide([SCREEN], 0)
    while g.step.pose != 2:
        hold(g)
    count = len(g.samples)
    g.skip_poses(g.ready)
    assert len(g.samples) == count and g.step.pose is None
    g.back(g.ready)
    assert g.step.pose == 1
    g.skip_poses(g.ready)
    assert g.step.pose is None and len(g.samples) == count - 1
    g.push(g.ready, sample(g))
    g.toggle_pause(g.ready + 100)
    g.push(g.ready + 200, sample(g))
    assert g.paused and not g.frames
    g.toggle_pause(g.ready + 300)
    g.push(g.ready - 1, sample(g))
    assert not g.frames
    while not g.step.check:
        hold(g)
    assert g.target[1:] == CHECKS[0]
    g.back(g.ready)
    assert not g.step.check and not g.step.pair and g.model is None
    hold(g)
    assert g.step.check and g.step.pair
    assert finish(g).checks[SCREEN.name].landed == 4


def test_each_display_is_visited_once_with_independent_checks_in_all_four_directions(
    tmp_path,
):
    from ambient.desktop.preferences import load_map, store_map

    screens = [
        Screen("left", -1080, -300, 1080, 1920),
        Screen("wide", 0, 0, 3440, 1440),
    ]
    g = Guide(screens, 0)
    assert len(g.steps) == 2 * 18 + 4
    assert [p.target[0] for p in g.steps] == [screens[0]] * 18 + [screens[1]] * 22
    assert [p.target[0] for p in g.steps if p.pose] == [screens[1]] * 4
    for s in screens:
        near = [p for p in g.steps if p.pair and p.target[0] == s]
        assert len(near) == 8
        directions = set()
        for a, b in zip(near[::2], near[1::2]):
            assert a.pair == b.pair and a.check and not b.check
            delta = np.subtract(s.point(*b.target[1:]), s.point(*a.target[1:]))
            directions.add(tuple(np.round(delta).astype(int)))
        d = PAIR_SPACING
        assert directions == {(0, d), (0, -d), (d, 0), (-d, 0)}
    model = finish(g)
    fit, checks = g.measurements()
    assert len(fit) == 22 and {p.point for p in fit}.isdisjoint(p.point for p in checks)
    np.testing.assert_array_equal(GazeMap.fit(fit).weights, model.weights)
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
        assert len(repeated.steps) == (18 if just_checks else 20)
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
    plain = [
        p
        for p, step in zip(g.samples, g.steps)
        if not (step.check or step.pair or step.pose)
    ]
    assert len(plain) == len(NINE)
    baseline = GazeMap.fit(plain)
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
        for step in guide.steps:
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
    _, checks = g.measurements()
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
    assert (
        len(desk.guide.targets) == 22
        and not desk.devices.mic
        and not desk.session.enabled
    )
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
    while desk.guide.step.pose != 3:
        dot()
    clock = desk.guide.ready
    below = observation(*s.point(0.5, 0.5), (0, -2, 0))
    desk.frame(clock, below, "", None)
    assert item(board, "calibrationDot").property("status") == "adjust"
    assert "chin" in item(board, "poseHint").property("text")
    item(board, "confirmPose")
    key(Qt.Key_Return)
    assert desk.guide.manual
    for _ in range(10):
        clock += 100
        desk.frame(clock, below, "", None)
    assert desk.guide.step.pose == 4 and not desk.guide.manual
    clock += bridge.CAPTURE_MS
    desk.pump()
    item(board, "skipPoses")
    key(Qt.Key_Space)
    assert desk.guide.step.pose is None
    while not desk.guide.step.pair:
        dot()
    clock = desk.guide.ready
    desk.pump()
    QTest.qWait(20)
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
    assert desk.state["reviewMode"] == "calibrate"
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
    assert len(desk.guide.targets) == 22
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


def test_chin_on_left_display_can_be_confirmed_without_faking_eye_data():
    left = Screen("left", -1080, -400, 1080, 1920)
    guide = Guide([left], 0)
    while guide.step.pose != 3:
        hold(guide)
    stamp = guide.ready
    near = observation(*left.point(0.5, 0.5), (0, -2, 0))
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
    for t in range(stamp + 100, stamp + 900, 100):
        guide.push(t, near)
    assert guide.step.pose == 3
    guide.push(stamp + 900, near)
    assert guide.step.pose == 4 and not guide.manual
    assert guide.samples[-1].features == near and len(guide.samples[-1].frames) == 9
    assert finish(guide).checks[left.name].precise(left)


def test_chin_threshold_jitter_can_settle_but_an_unsteady_override_cannot():
    guide = Guide([SCREEN], 0)
    while guide.step.pose != 3:
        hold(guide)
    for i in range(9):
        angle = 3.6 if i % 2 == 0 else 3.3
        guide.push(guide.ready + 100 * i, observation(960, 540, (0, -angle, 0)))
    assert guide.step.pose == 4
    guide.push(guide.ready, observation(960, 540))
    guide.confirm_pose(guide.ready)
    for i in range(9):
        guide.push(guide.ready + 100 * (i + 1), observation(960, 540, (0, i, 0)))
    assert guide.step.pose == 4 and not guide.manual and not guide.progress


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


def test_animation_uses_camera_time_to_reject_late_pursuit_and_never_fits_travel():
    g = Guide([SCREEN], 0)
    hold(g)
    g.skip_poses(g.ready)
    g.reveal(g.last_ms + 200)
    flight = g.flight
    assert flight.at(flight.start - 1) == flight.origin
    assert flight.at(flight.end) == flight.target
    assert (
        flight.target[0]
        < flight.at(flight.start + flight.duration // 2)[0]
        < flight.origin[0]
    )
    # Finish following late. This includes several valid, open-eye
    # observations after the landing that are still in motion.
    for ms in range(flight.start, flight.end + 301, 50):
        f = observation(*SCREEN.point(*flight.at(ms - 425)))
        g.push(ms, f)
        assert not g.frames and not g.progress
    target = sample(g)
    for ms in range(flight.end + 350, flight.end + 1551, 50):
        g.push(ms, target)
    assert len(g.samples) == 2
    assert all(tuple(row) == target for row in g.samples[-1].frames)
    assert g.samples[-1].features == target


def test_guide_pause_and_back_during_travel_discard_motion_samples():
    g = Guide([SCREEN], 0)
    for _ in range(5):
        hold(g)
    g.reveal(g.last_ms + 200)
    stamp = g.flight.end - 70
    g.push(stamp, sample(g))
    assert g.pursuit and not g.frames
    g.push(stamp + 10, None)
    assert not g.pursuit and g.status == "lost"
    g.toggle_pause(stamp + 20)
    assert not g.flight and not g.frames
    g.toggle_pause(stamp + 40)
    assert not g.flight and g.progress == 0
    hold(g)
    g.reveal(g.last_ms + 200)
    g.push(g.flight.start + 50, sample(g))
    assert g.pursuit
    g.back(g.flight.start + 100)
    assert not g.flight and not g.pursuit and g.target[1:] == NINE[1]


@pytest.mark.parametrize("fps,delay", [(10, 300), (20, 175), (30, 60)])
def test_follow_one_flight_with_delayed_eyes_and_a_blink(fps, delay):
    g = Guide([SCREEN], 0)
    blinks = 0
    while not g.result:
        before = len(g.samples)
        start = g.last_ms
        if before:
            start += 150
            g.reveal(start)
        actual = g.target
        target = sample(g)
        for ms in range(start + 1, start + 5000, round(1000 / fps)):
            if g.flight:
                xy = SCREEN.point(*g.flight.at(ms - delay))
                blink = not blinks and ms >= g.ready + 250
                if blink:
                    blinks += 1
                g.push(ms, None if blink else observation(*xy))
            else:
                g.push(ms, target)
            if len(g.samples) > before:
                break
        assert len(g.samples) == before + 1, actual
        assert np.allclose(g.samples[-1].features, target, atol=1e-5)
    assert blinks == 1
    assert g.result.checks[SCREEN.name].precise(SCREEN)
    assert g.result.checks[SCREEN.name].landed == 4
