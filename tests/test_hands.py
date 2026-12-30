"""The live desktop treats a two-hand pose as one deliberate input."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtTest import QTest

from ambient.config import Config
from ambient.desktop import actuation, bridge, workers
from ambient.gestures import (
    HAND_ACTIONS,
    LEGACY_POSES,
    SIZE,
    Hand,
    HandFilter,
    identify,
    observation,
)
from ambient.settings import Controls, Hands
from tests.qt_helpers import click_control, feed_hands, item, mock_calibration
from tests.test_desktop import POINT


def result(*entries):
    def category(name, score):
        return [SimpleNamespace(category_name=name, score=score)]

    def landmarks(start):
        return [
            SimpleNamespace(x=start + i * 0.02, y=i**2 * 0.001, z=i * 0.01)
            for i in range(21)
        ]

    return SimpleNamespace(
        gestures=[category(pose, score) for _, pose, score in entries],
        handedness=[category(side, 0.99) for side, *_ in entries],
        hand_landmarks=[landmarks(0.5 * i) for i, _ in enumerate(entries)],
        hand_world_landmarks=[landmarks(0) for _ in entries],
    )


def test_worker_keeps_both_hands_and_only_absence_counts_as_release():
    frame = result(("Right", "Closed_Fist", 0.96), ("Left", "Pointing_Up", 0.98))
    hands = workers.hand_sample(frame, 2)
    assert [(h.side, h.label) for h in hands] == [
        ("right", "Closed_Fist"),
        ("left", "Unknown"),
    ]
    assert [h.wire[0][0] for h in hands] == [2, 1]
    assert all(len(h.wire) == 21 and len(h.shape) == SIZE for h in hands)
    frame.gestures.clear()
    frame.hand_world_landmarks.pop()
    incomplete = workers.hand_sample(frame, 2)
    assert observation(incomplete) == ("both", "Unknown", [])
    assert all(h.wire for h in incomplete)
    assert observation(workers.hand_sample(result(), 2)) == ("", "None", [])


def test_invalid_landmarks_and_low_confidence_interrupt_every_pose():
    frame = result(("Left", "Closed_Fist", 0.96))
    frame.hand_landmarks[0][4].x = float("nan")
    assert observation(workers.hand_sample(frame, 1)) == ("left", "Unknown", [])
    frame.gestures[0][0].category_name = "Open_Palm"
    assert observation(workers.hand_sample(frame, 1))[1] == "Unknown"
    frame = result(("Left", "Open_Palm", 0.55))
    assert observation(workers.hand_sample(frame, 1))[1] == "Unknown"


@pytest.mark.parametrize("retired", LEGACY_POSES)
def test_retired_poses_are_inert_and_can_be_recorded(retired):
    settings = (
        Config(
            f'[desktop]\nconfirm_gesture=true\n[hands.bindings]\n{retired}="confirm"'
        )
        .select()[0]
        .settings
    )
    assert settings.hands.actions() == {"Open_Palm": "cancel", "Closed_Fist": "ignore"}
    (hand,) = workers.hand_sample(result(("Left", retired, 1)), 1)
    assert hand.label == "Unknown" and hand.shape
    assert identify(hand.label, hand.shape, {"Mine": hand.shape}) == "Mine"


def test_uncertain_sides_cannot_be_used_for_a_pair_or_a_left_only_gesture():
    frame = result(("Left", "Closed_Fist", 0.42), ("Left", "Unknown", 0.99))
    hands = workers.hand_sample(frame, 1)
    assert all(not h.side and h.wire and h.label == "Unknown" for h in hands)
    assert observation(hands) == ("both", "Unknown", [])
    frame.handedness[1][0].category_name = "Right"
    frame.handedness[0][0].score = 0.6
    hands = workers.hand_sample(frame, 1)
    assert observation(hands) == ("both", "Unknown", [])
    side, label, shape = observation(hands[:1])
    assert identify(label, shape, {"One": shape}, side, {"One": "left"}) == "Unknown"
    frame.gestures[1][0].category_name = "Open_Palm"
    assert observation(workers.hand_sample(frame, 1)) == ("both", "Unknown", [])


def test_simultaneous_match_is_order_independent_and_rejects_one_bad_half():
    a, b = [1.0] * SIZE, [1.5] * SIZE
    left, right = (
        Hand("left", "Unknown", shape=a),
        Hand("right", "Closed_Fist", shape=b),
    )
    poses = {"Left": a, "Right": a, "Together": a + b}
    sides = {"Left": "left", "Right": "right"}
    Hands(poses=poses, sides=sides)

    def match(*hands):
        side, label, shape = observation(hands)
        return identify(label, shape, poses, side, sides)

    assert match(left) == "Left"
    assert match(replace(left, side="right")) == "Right"
    assert match(left, right) == match(right, left) == "Together"
    assert match(replace(left, shape=b), replace(right, shape=a)) == "Unknown"
    assert match(left, replace(right, shape=[1.63] * SIZE)) == "Unknown"
    assert match(left, replace(right, side="")) == "Unknown"
    assert match(left, replace(right, label="Open_Palm")) == "Together"
    assert match(replace(left, label="Open_Palm"), right) == "Together"
    assert match(right) == "Closed_Fist"
    with pytest.raises(ValueError, match="similar"):
        Hands(poses=poses, sides={"Left": "left"})
    with pytest.raises(ValueError, match="similar"):
        Hands(poses={**poses, "Same": a + b}, sides=sides)


@pytest.mark.parametrize(
    "length, scope",
    [(SIZE, "both"), (SIZE * 2, "left"), (SIZE, "invalid"), (SIZE * 2 - 1, "both")],
)
def test_invalid_templates_rejected(length, scope):
    with pytest.raises(ValueError):
        Hands(poses={"Pose": [0.1] * length}, sides={"Pose": scope})


def test_changing_hands_restarts_hold_and_pair_cannot_fall_back_to_single():
    f = HandFilter(Controls(), 600)
    assert not f.observe(100, "None")
    assert f.observe(200, "None") == "None"
    assert not any(f.observe(ms, "Closed_Fist", "left") for ms in range(300, 900, 100))
    assert not any(
        f.observe(ms, "Closed_Fist", "right") for ms in range(900, 1500, 100)
    )
    assert f.observe(1500, "Closed_Fist", "right") == "Closed_Fist"
    f.observe(1600, "None")
    f.observe(1700, "None")
    assert not f.observe(1800, "Unknown", "both")
    assert not any(
        f.observe(ms, "Closed_Fist", "left") for ms in range(1900, 3100, 100)
    )
    assert not f.observe(3100, "Open_Palm", "right")


@pytest.fixture
def demo(workspace, monkeypatch):
    d = workspace
    clock = SimpleNamespace(now=20000)
    monkeypatch.setattr(bridge, "now_ms", lambda: clock.now)
    monkeypatch.setattr(actuation, "execute", lambda *_: pytest.fail("acted"))
    screen = mock_calibration(d)
    d.devices.models["hands"] = "ready"
    d.edit("level", 3)
    d.devices.hands = True
    d.stateChanged.emit()
    click_control(d, "calibrateHands")
    assert all(
        item(d.window, s + "HandView").property("status") == "Example"
        for s in ("left", "right")
    )
    click_control(d, "previewHands")
    assert d.hands.testing and not d.can_request

    def frame(*hands, steps=1, gap=100):
        for i in range(steps):
            clock.now += gap
            d.session.observe(
                clock.now, replace(POINT, ms=clock.now, x=250, y=180, screen=screen)
            )
            feed_hands(d, clock.now, list(hands if i % 2 else reversed(hands)))

    return d, frame


LEFT = Hand("left", "Unknown", [[0.05 * i, i * 0.02] for i in range(21)], [0.5] * SIZE)
RIGHT = Hand(
    "right",
    "Closed_Fist",
    [[1.5 - 0.03 * i, i * 0.01] for i in range(21)],
    [1.1] * SIZE,
)


def test_record_preview_save_and_rehearse_two_hands(demo):
    d, frame = demo
    item(d.window, "poseHands").setProperty("currentIndex", 4)
    item(d.window, "capturePose").click()
    frame(LEFT, steps=8)
    assert not d.hands.frames and "both" in d.hands.preview["hint"]
    frame(RIGHT, LEFT, steps=3)
    assert d.hands.preview["progress"] == pytest.approx(3 / 7)
    frame(LEFT, replace(RIGHT, side=""))
    assert not d.hands.frames
    frame(LEFT, RIGHT, steps=5)
    frame(LEFT, RIGHT, gap=250)
    assert len(d.hands.frames) == 1
    frame(LEFT, replace(RIGHT, label="Open_Palm"))
    assert len(d.hands.frames) == 2 and not d.hands.preview["hint"]
    frame(LEFT, RIGHT, steps=7)
    assert d.hands.captured == LEFT.shape + RIGHT.shape
    assert not d.session.pending
    for h in [LEFT, RIGHT]:
        assert item(d.window, h.side + "HandView").property("detected")
        assert d.hands.preview["panels"][h.side]["wire"] == h.wire
    frame()
    assert d.hands.preview["captured"]
    item(d.window, "poseName").setProperty("text", "Together")
    item(d.window, "poseAction").setProperty(
        "currentIndex", HAND_ACTIONS.index("point")
    )
    item(d.window, "savePose").click()
    hands = Config(d.prefs.path.read_text()).select()[0].settings.hands
    assert hands.side("Together") == "both"
    assert hands.actions()["Together"] == "point"
    frame(LEFT, RIGHT, steps=10)
    assert d.hands.preview["label"] == "Together" and not d.session.pending
    assert d.hands.preview["action"] == "Move pointer"
    d.hands.expire(d.hands.last + 351)
    assert not d.hands.preview["panels"]
    click_control(d, "navCommands")
    click_control(d, "tabHands")
    assert item(d.window, "gesture-Together").property("currentText") == "Move pointer"
    item(d.window, "searchGestures").setProperty("text", "both hands")
    QTest.qWait(25)
    assert item(d.window, "gestureList").property("count") == 1
    d.action("rehearse")
    frame(steps=2)
    frame(LEFT, steps=7)
    assert not d.session.pending
    frame(LEFT, RIGHT, steps=6)
    assert not d.session.pending
    frame(LEFT, RIGHT)
    assert d.session.pending
    frame(LEFT, replace(RIGHT, label="Open_Palm"))
    assert d.session.pending
    frame(steps=2)
    frame(replace(RIGHT, label="Open_Palm"), steps=7)
    assert not d.session.pending
    assert not d.session.hand.neutral
    frame(LEFT, RIGHT, steps=8)
    assert not d.session.pending
    item(d.window, "resetPose").click()
    QTest.qWait(40)
    item(d.window, "removePose").click()
    assert "Together" not in d.session.bindings
    assert not Config(d.prefs.path.read_text()).select()[0].settings.hands.poses


def test_side_specific_capture_and_retake(demo):
    d, frame = demo
    d.hands.record("left")
    frame(RIGHT, steps=8)
    assert not d.hands.frames
    frame(LEFT, steps=7)
    assert d.hands.save("Left pinch", "scroll_up")
    d.hands.record("right")
    other = replace(LEFT, side="right")
    frame(other, steps=7)
    assert d.hands.save("Right pinch", "scroll_down")
    for hand, title in [(LEFT, "Left pinch"), (other, "Right pinch")]:
        frame(hand)
        assert d.hands.preview["label"] == title
    d.hands.record("auto")
    frame(LEFT, steps=5)
    frame(other, steps=4)
    assert len(d.hands.frames) == 4
    d.hands.record("")
    assert not d.hands.recording and not d.hands.frames
    d.hands.bind("Left pinch", "")
    assert d.session.hands.sides == {"Right pinch": "right"}


@pytest.mark.parametrize(
    "key,title", [("Open_Palm", "Open palm"), ("Closed_Fist", "Closed fist")]
)
def test_pose_presets_support_capture_scope_rebinding_and_restore(demo, key, title):
    d, frame = demo
    original = d.session.bindings[key]
    d.hands.record("left")
    frame(replace(LEFT, label=key), steps=7)
    assert d.hands.captured == LEFT.shape
    item(d.window, "poseName").setProperty("text", title)
    item(d.window, "poseAction").setProperty(
        "currentIndex", HAND_ACTIONS.index("point")
    )
    item(d.window, "savePose").click()
    QTest.qWait(40)
    assert d.session.bindings[key] == original
    item(d.window, "confirmReplacePose").click()
    assert d.session.bindings[key] == "point"
    assert d.session.hands.side(key) == "left"
    frame(replace(LEFT, label="Unknown"))
    assert d.hands.preview["label"] == title
    frame(replace(RIGHT, label=key))
    assert d.hands.preview["label"] == "Unknown"
    click_control(d, "navCommands")
    click_control(d, "tabHands")
    click_control(d, "pose-" + key)
    assert item(d.window, "gesture-" + key).property("currentText") == "Move pointer"
    item(d.window, "gestureSide").activated.emit(2)
    d.hands.bind(key, "confirm")
    assert d.session.hands.side(key) == "right"
    assert d.session.bindings[key] == "confirm"
    click_control(d, "enablePose-" + key)
    assert d.session.bindings[key] == "ignore"
    assert (
        Config(d.prefs.path.read_text()).select()[0].settings.hands.binding(key)
        == "confirm"
    )
    click_control(d, "enablePose-" + key)
    assert d.session.bindings[key] == "confirm"
    item(d.window, "resetPose").click()
    assert d.session.bindings[key] == original
    assert key not in d.session.hands.poses
    assert not d.session.hands.sides


def test_side_scoped_preset_filters_classifier_and_accepts_user_shape():
    shape = [1.5] * SIZE
    sides = {"Open_Palm": "left"}
    assert identify("Open_Palm", shape, {}, "right", sides) == "Unknown"
    assert identify("Open_Palm", shape, {}, "left", sides) == "Open_Palm"
    assert identify("Open_Palm", shape, {"Five": shape}, "right", sides) == "Five"


def test_a_different_palm_interrupted_capture(demo):
    d, frame = demo
    d.hands.record("auto")
    frame(LEFT, steps=6)
    moved = replace(LEFT, wire=[[x + 0.9, y] for x, y in LEFT.wire])
    frame(moved)
    assert not d.hands.captured and len(d.hands.frames) == 1
