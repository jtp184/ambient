"""End-to-end transitions between inert setup, rehearsal and active inputs."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest

from ambient.desktop import actuation, bridge, workers
from ambient.desktop.controls import ACTIONS, KEYS
from ambient.desktop.tracking import Point
from ambient.gestures import Hand
from tests.qt_helpers import (
    StubWorker,
    click_control,
    fake_mic,
    item,
    mock_calibration,
    overlay,
)


@pytest.fixture
def ready(workspace, monkeypatch):
    d = workspace
    fake_mic(d, monkeypatch)
    monkeypatch.setattr(actuation, "current_window", lambda _: None)
    monkeypatch.setattr(
        actuation, "execute", lambda *_: pytest.fail("sent desktop action")
    )
    clock = SimpleNamespace(now=10000)
    monkeypatch.setattr(bridge, "now_ms", lambda: clock.now)
    d.devices.models["voice"] = "ready"
    screen = mock_calibration(d)
    d.navigate.emit("Workspace")
    d.window.requestActivate()
    QTest.qWait(45)

    def observe(ms=0, x=320):
        clock.now += ms
        p = Point(clock.now, screen, x, 280, 24, 22, 1, True, True, "Gaze settled")
        d.session.observe(clock.now, p)
        d.refresh_live()
        return clock.now

    return d, observe


def test_setup_and_recovery_are_passive(workspace, monkeypatch):
    d = workspace
    monkeypatch.setattr(
        workers, "Worker", lambda *_: pytest.fail("unexpected input or download")
    )
    assert d.control("status")["attention"] == "off"
    for name in ("navSetup", "quicksetup", "quickwhistles", "quickvoice"):
        with pytest.raises(AssertionError):
            item(d.window, name)
    click_control(d, "navSettings")
    assert d.window.property("page") == "Settings"
    assert d.window.property("settingsIndex") == 0
    assert item(d.window, "cameraReadiness").property("text") == "Get gaze model"
    d.devices.models["gaze"] = "mismatch"
    d.stateChanged.emit()
    click_control(d, "cameraReadiness")
    assert (
        d.window.property("page") == "Settings"
        and d.window.property("settingsIndex") == 0
    )
    item(d.window, "model-gaze")
    click_control(d, "navWorkspace")
    d.devices.models["gaze"] = "ready"
    d.edit("desktop.camera", "/dev/video6")
    assert "disconnect" in item(d.window, "nextTitle").property("text")
    click_control(d, "next")
    assert d.window.property("page") == "Settings"
    item(d.window, "cameraInput")
    d.edit("level", 0)
    click_control(d, "navWorkspace")
    click_control(d, "next")
    assert d.window.property("settingsIndex") == 1
    item(d.window, "level")
    click_control(d, "navCalibration")
    click_control(d, "calibrateWhistles")
    assert (
        d.window.property("page") == "Calibration"
        and d.window.property("calibrationIndex") == 2
    )
    click_control(d, "calibrateVoice")
    assert d.window.property("page") == "Calibration"
    assert not d.devices.active and not d.can_request


def test_workspace_preview_is_passive_and_opens_calibration(ready):
    d, gaze = ready
    gaze()
    detail = item(d.window, "nextDetail").property("text")
    assert (
        "Desktop actions are off" if d.state["linux"] else "require an X11 session"
    ) in detail
    assert item(d.window, "next").property("text") == "Calibration"
    for name in (
        "nextTitle",
        "quickpoint",
        "quicklens",
        "quickfocus",
        "quickarm",
        "inputVoice",
    ):
        with pytest.raises(AssertionError):
            item(d.window, name)
    assert not d.window.property("localEnter")
    click_control(d, "next")
    assert d.window.property("page") == "Calibration"
    assert d.window.property("calibrationIndex") == 0
    click_control(d, "calibrateActions")
    assert not d.session.rehearsing and not d.devices.active
    click_control(d, "rehearse")
    assert d.window.property("practicingActions")
    click_control(d, "practice-point")
    assert d.aim
    click_control(d, "calibrateGaze")
    assert not d.aim and not d.session.rehearsing
    assert not d.session.enabled and not d.devices.active


def test_leaving_action_practice_drops_pending_command_and_its_microphone(ready):
    d, gaze = ready
    click_control(d, "navCalibration")
    click_control(d, "calibrateActions")
    click_control(d, "rehearse")
    click_control(d, "micDock")
    d.pump()
    mic = d.devices.active["mic"]
    gaze(700)
    d.shortcut("point")
    assert d.session.pending and not mic.closed
    click_control(d, "navWorkspace")
    assert not d.session.pending and not d.session.rehearsing and mic.closed
    assert not d.session.enabled and d.devices.camera
    d.action("confirm")
    assert not d.session.pending

    # A continuous input that was already running is independent of practice.
    d.action("use-voice")
    d.pump()
    mic = d.devices.active["mic"]
    click_control(d, "navCalibration")
    click_control(d, "rehearse")
    click_control(d, "rehearse")
    assert not d.session.rehearsing and not mic.closed


def test_calibration_practice_needs_two_distinct_presses_and_an_unchanged_target(ready):
    d, gaze = ready
    click_control(d, "navCalibration")
    click_control(d, "calibrateActions")
    click_control(d, "rehearse")
    assert d.session.rehearsing and not d.session.enabled
    assert d.control("status")["rehearsing"]
    assert d.window.property("page") == "Calibration"
    assert d.window.property("practicingActions")
    gaze()
    click_control(d, "practice-point")
    assert d.aim and not d.session.history
    gaze(600)
    QTest.keyPress(d.window, Qt.Key_Return)
    assert d.live["confirm"] and d.live["onTarget"]
    # The offscreen plugin ignores WindowDoesNotAcceptFocus on the outline.
    d.window.requestActivate()
    QTest.qWait(40)
    proposal = d.session.pending
    QCoreApplication.sendEvent(
        d.window, QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier, "\r", True)
    )
    QTest.keyRelease(d.window, Qt.Key_Return)
    for action in ("arm", "point", "focus", "lens", "speak-once"):
        d.action(action)
    assert d.session.pending is proposal
    assert not d.devices.active
    gaze(120, 600)
    assert not d.live["onTarget"]
    QTest.keyClick(d.window, Qt.Key_Return)
    assert not d.session.pending and d.message["kind"] == "cancel"
    gaze(100)
    d.shortcut("point")
    gaze(20)
    QTest.keyClick(d.window, Qt.Key_Enter)
    assert not d.session.pending and d.message["kind"] == "preview"
    assert "Confirmed" in item(d.window, "practiceFeedback").property("text")
    d.shortcut("point")
    d.shortcut("cancel")
    assert not d.session.pending and d.session.rehearsing
    click_control(d, "preview")
    assert not d.session.rehearsing and not d.session.enabled


def test_plain_enter_cannot_confirm_close(ready, monkeypatch):
    d, gaze = ready
    d.edit("desktop.allow_close", True)
    win = actuation.Window(1, 12345, (0, 0, 800, 600), (320, 280), (0, 0, 800, 600))
    monkeypatch.setattr(actuation, "current_window", lambda _: win)
    d.session.enabled = True
    d.action("speak-once")
    d.pump()
    stamp = gaze(10)
    serial = d.session.serial
    d.handle("onset", (stamp, serial))
    d.handle("final", (stamp, serial, "close"))
    d.refresh_live()
    assert d.live["sensitive"] and d.session.pending
    # The offscreen plugin ignores WindowDoesNotAcceptFocus on the outline.
    d.window.requestActivate()
    QTest.qWait(40)
    assert d.window.isActive() and not d.window.property("localEnter")
    QTest.keyClick(d.window, Qt.Key_Return)
    assert d.session.pending
    QTest.keyClick(d.window, Qt.Key_Escape)
    assert not d.session.pending and not d.devices.mic


def test_one_command_waits_for_mic_and_releases_before_confirming(ready):
    d, gaze = ready
    click_control(d, "next")
    click_control(d, "calibrateActions")
    click_control(d, "rehearse")
    click_control(d, "practice-arm")
    assert d.state["oneCommand"] and d.state["mic"] == "starting"
    mic = d.devices.active["mic"]
    assert not mic.messages and not d.session.armed
    d.playback.read("Don't compete with microphone startup")
    assert not d.playback.busy and "cancel" in d.message["text"]
    now = gaze(3200)
    d.pump()
    serial, deadline = mic.messages[-1]
    assert deadline == now + d.state["timing"]["arm_ms"]
    assert d.live["preparing"]
    d.handle("armed", (serial,))
    d.handle("onset", (now, serial))
    d.handle("final", (now, serial - 1, "point here"))
    assert not mic.closed
    d.handle("final", (now, serial, "point here"))
    d.refresh_live()
    assert mic.closed and not d.devices.mic and not d.control("status")["one_command"]
    assert d.live["confirm"] and d.live["onTarget"]
    # The offscreen plugin ignores WindowDoesNotAcceptFocus on the outline.
    d.window.requestActivate()
    QTest.qWait(40)
    click_control(d, "practiceConfirm")
    assert d.message["kind"] == "preview" and not d.session.pending
    assert d.devices.camera and d.session.rehearsing


@pytest.mark.parametrize(
    "boundary",
    [
        "cancel",
        "mic-off",
        "timeout",
        "gap",
        "overrun",
        "error",
        "unknown",
        "hide",
        "stop",
        "edit",
        "preview",
    ],
)
def test_one_command_never_leaks_into_a_later_request(ready, boundary):
    d, gaze = ready
    d.action("speak-once")
    mic = d.devices.active["mic"]
    if boundary != "cancel":
        d.pump()
    serial = d.session.serial
    if boundary == "timeout":
        gaze(3000)
        d.pump()
    elif boundary in ("gap", "overrun"):
        d.handle(boundary, (gaze(), serial))
    elif boundary == "unknown":
        d.handle("onset", (gaze(), serial))
        d.handle("final", (gaze(), serial, "not a recognized action"))
    elif boundary == "edit":
        d.edit("desktop.show_marker", False)
    elif boundary == "error":
        mic.events_to_send.append(("onset", gaze(50) - 500, serial))
        d.pump()
    else:
        d.action(boundary)
    assert mic.closed and not d.devices.mic_once and "mic" not in d.devices.active
    assert not (d.session.armed or d.session.pending or d.session.router.speech)
    d.handle("final", (0, serial, "point here"))
    assert not d.session.pending and not d.devices.mic


def test_continuous_inputs_interchange_and_only_explicit_ui_can_escalate(ready):
    d, gaze = ready
    assert KEYS["r"] == "preview" and "preview" in ACTIONS
    assert not {
        "control",
        "camera",
        "speak-once",
        "use-voice",
        "use-whistles",
        "mic",
        "whistle-mic",
    }.intersection(ACTIONS)
    d.edit("desktop.whistle", True)
    d.edit("whistle.mode", "both")
    d.edit("whistle.patterns.preview", "up-down")
    d.edit("whistle.patterns.stop", "down-up")
    d.session.enabled = True
    d.stateChanged.emit()
    click_control(d, "micDock")
    assert not d.devices.active
    click_control(d, "inputVoice")
    d.pump()
    mic = d.devices.active["mic"]
    assert d.devices.mic_mode == "voice" and not d.session.armed
    click_control(d, "micOptions")
    click_control(d, "inputWhistles")
    d.pump()
    assert mic.closed and d.devices.mic_mode == "whistle" and d.session.enabled
    mic = d.devices.active["mic"]
    d.handle("whistle", (gaze(100), "rise", None))
    assert not d.session.armed
    click_control(d, "micOptions")
    click_control(d, "inputVoice")
    d.pump()
    assert mic.closed and d.devices.mic_mode == "voice"
    mic = d.devices.active["mic"]
    d.handle("whistle", (gaze(100), "rise", None))
    assert d.session.armed
    d.handle("whistle", (gaze(50), "up-down", d.session.serial))
    assert not d.session.enabled and not d.session.armed and not mic.closed
    assert d.control("status")["attention"] == "watching"
    d.action("rehearse")
    gaze(500)
    d.action("point")
    assert d.session.pending
    d.handle("whistle", (gaze(100), "down-up", None))
    assert not d.session.pending and not d.session.rehearsing
    assert mic.closed and d.attention == "off" and not d.devices.active


def test_compact_start_one_command_then_downgrade(ready):
    d, _ = ready
    d.session.enabled = True
    d.action("hide")
    dock = overlay("dock")
    item(dock, "dockExpand").click()
    item(dock, "dockOnce").click()
    d.pump()
    assert d.devices.mic_once and d.session.armed
    mic = d.devices.active["mic"]
    item(dock, "dockExpand").click()
    item(dock, "dockPreview").click()
    assert not d.session.enabled and mic.closed and d.compact
    item(dock, "dockVoice").click()
    d.pump()
    mic = d.devices.active["mic"]
    item(dock, "dockMute").click()
    assert d.devices.camera and mic.closed
    item(dock, "dockStop").click()
    assert d.attention == "off" and not d.devices.active


def test_hand_level_switch_reuses_camera_and_requires_a_fresh_neutral_pose(ready):
    d, gaze = ready
    d.devices.models["hands"] = "ready"
    d.edit("hands.bindings.Closed_Fist", "confirm")
    d.action("use-voice")
    d.pump()
    mic = d.devices.active["mic"]
    camera = StubWorker()
    d.devices.active["camera"] = camera
    d.session.enabled = True
    for level in (3, 2, 3):
        d.edit("level", level)
    assert camera.messages == [
        ("hands", 1, True),
        ("hands", 2, False),
        ("hands", 3, True),
    ]
    assert not d.session.enabled and d.attention == "watching"
    assert not camera.closed and not mic.closed and d.state["changingHands"]
    camera.events_to_send.extend(
        [
            ("hands", 1, True, ""),
            ("hand", gaze(), [Hand("left", "Open_Palm")]),
            ("hands", 2, False, ""),
        ]
    )
    d.pump()
    assert not d.devices.hands and d.state["changingHands"]
    camera.events_to_send.append(("hands", 3, True, ""))
    d.pump()
    assert d.attention == "attentive"
    d.action("rehearse")
    gaze(700)
    d.action("point")
    for label in ["Closed_Fist"] * 8 + ["None"] * 2 + ["Closed_Fist"] * 6:
        d.handle("hand", (gaze(100), [] if label == "None" else [Hand("left", label)]))
    d.refresh_live()
    assert (
        d.live["canGesture"]
        and d.live["handReady"]
        and 0.7 < d.live["handProgress"] < 1
    )
    d.handle("hand", (gaze(100), [Hand("left", "Closed_Fist")]))
    assert d.message["kind"] == "preview" and not d.session.pending
    d.action("arm")
    for label in ["None"] * 2 + ["Open_Palm"] * 6:
        d.handle("hand", (gaze(100), [] if label == "None" else [Hand("left", label)]))
    assert d.session.armed
    d.handle("hand", (gaze(100), [Hand("left", "Open_Palm")]))
    assert not d.session.armed and not mic.closed
    d.edit("level", 2)
    assert not d.devices.hands and not camera.closed and not mic.closed
    d.edit("level", 0)
    assert camera.closed and mic.closed and d.attention == "off"


def test_check_again_compares_saves_and_discards_without_refitting(ready):
    d, gaze = ready
    saved = d.model
    original = d.map_path.read_bytes()
    d.navigate.emit("Calibration")
    QTest.qWait(40)

    def finish(shift):
        guide = d.guide
        assert guide.previous is saved and guide.split == 0
        assert len(guide.targets) == 5
        for _, u, v in guide.targets:
            u += shift
            sample = (u * 20, v * 20, u * 0.2, v * 0.2, *([0.1] * 9))
            for ms in range(guide.ready, guide.ready + 501, 100):
                d.frame(ms, sample, "", None)
            gaze(bridge.CAPTURE_MS)
            d.pump()
        assert not d.guide and not d.can_request
        assert d.model is saved and d.proposal.weights is saved.weights
        assert d.state["reviewMode"] == "check"
        assert d.map_path.read_bytes() == original
        QTest.qWait(40)
        return d.accuracy()[0]

    item(d.window, "checkMap").click()
    scores = finish(0.3)
    assert scores["regression"] and scores["grade"] == "Preview"
    assert scores["saved"]["grade"] == "Pointer"
    assert scores["p90"] > scores["saved"]["p90"]
    assert item(d.window, "retryMap").property("text") == "Repeat check"
    item(d.window, "retryMap").click()
    scores = finish(0.01)
    assert not scores["regression"]
    item(d.window, "discardMap").click()
    assert d.map_path.read_bytes() == original and d.model is saved and d.can_request
    item(d.window, "checkMap").click()
    scores = finish(0.03)
    assert item(d.window, "saveMap").property("text") == "Save checks"
    item(d.window, "saveMap").click()
    assert d.map_path.read_bytes() != original and d.can_request
    assert d.model.weights is saved.weights
    assert d.accuracy()[0]["median"] == scores["median"]
    assert d.window.property("page") == "Workspace"


def test_dock_camera_guidance_opens_devices_without_starting_capture(workspace):
    d = workspace
    click_control(d, "navSettings")
    click_control(d, "tabAppearance")
    d.action("hide")
    dock = overlay("dock")
    item(dock, "dockExpand").click()
    item(dock, "dockCamera").click()
    QTest.qWait(50)
    assert not d.compact and not d.devices.active
    assert d.window.property("page") == "Settings"
    assert d.window.property("settingsIndex") == 0
    item(d.window, "cameraReadiness")


def test_dock_camera_requires_explicit_start_and_recovers_corrupt_map(
    ready, monkeypatch
):
    d, _ = ready
    d.map_path.write_text("broken")
    d.stop()
    d.devices.models["gaze"] = "ready"
    worker = StubWorker(("camera", "example camera", 1280, 720, "wide"))
    monkeypatch.setattr(workers, "Worker", lambda *_: worker)
    monkeypatch.setattr(
        workers,
        "cameras",
        lambda: [{"path": "/dev/video8", "id": "example camera", "label": "Example"}],
    )
    d.action("hide")
    dock = overlay("dock")
    assert not d.devices.active
    item(dock, "dockExpand").click()
    item(dock, "dockCamera").click()
    assert d.attention == "starting" and d.compact
    d.pump()
    assert not d.compact and d.window.property("page") == "Calibration"
    assert d.mirror and d.devices.camera and not d.tracker
    assert d.message["kind"] == "error" and "unreadable" in d.message["text"]
    assert not d.can_request and not d.session.enabled


def test_window_grade_offers_lens_and_failed_grade_stays_in_preview(ready):
    d, _ = ready
    d.x11 = True  # Exercise the X11 guidance without capturing a real desktop.
    (screen,) = d.screens

    def grade(p90):
        check = replace(d.model.checks[screen.name], p90=screen.short * p90)
        d.model = replace(d.model, checks={screen.name: check})
        d.use_map()
        d.stateChanged.emit()
        QTest.qWait(35)

    grade(0.22)
    assert d.state["canRequest"]
    click_control(d, "next")
    click_control(d, "calibrateActions")
    click_control(d, "rehearse")
    with pytest.raises(AssertionError):
        item(d.window, "practice-point")
    # This platform gives even passive X11 overlays keyboard focus. Check the
    # routed action synchronously before that synthetic focus change.
    item(d.window, "practice-lens").click()
    assert d.aim == "lens"
    d.action("cancel")
    click_control(d, "rehearse")
    grade(0.32)
    assert not d.can_request
    for mode in ("control", "rehearse", "speak-once"):
        d.action(mode)
        assert (
            not d.session.enabled and not d.session.rehearsing and not d.devices.active
        )
    click_control(d, "control")
    assert d.window.property("page") == "Settings"
    assert d.window.property("settingsIndex") == 0


def test_quiet_background_preserves_capture_stop_and_requests(ready):
    from ambient.desktop.session import Result

    d, gaze = ready
    d.window.setProperty("settingsIndex", 4)
    d.navigate.emit("Settings")
    QTest.qWait(50)
    item(d.window, "quiet_background").click()
    assert d.state["appearance"]["quiet_background"]
    d.action("use-voice")
    d.pump()
    d.action("hide")
    gaze(300)
    d.tracker.point = d.session.point(10300)
    d.refresh_live()
    bar, marker, dock = map(overlay, ["status", "marker", "dock"])
    item(dock, "dockStop")
    assert dock.isVisible() and not marker.isVisible() and not bar.isVisible()
    assert "Camera on" in dock.property("devices") and "Voice on" in dock.property(
        "devices"
    )
    d.show(Result("Completed", "done"))
    assert not bar.isVisible()
    d.show(Result("Preview a move", "preview"))
    assert bar.isVisible()
    d.action("arm")
    assert bar.isVisible() and marker.isVisible()
    d.action("cancel")
    assert not marker.isVisible()
    d.show(Result("Disconnected", "error"))
    assert bar.isVisible() and bar.property("heading") == "Disconnected"
    item(dock, "dockStop").click()
    assert not d.devices.mic and not d.devices.camera


def test_repeated_compact_launch_does_not_summon_the_panel(tmp_path, monkeypatch):
    from ambient.desktop import controls

    address = tmp_path / "alive"
    address.touch()
    commands = []
    monkeypatch.setattr(controls, "address", lambda: address)
    monkeypatch.setattr(controls, "request", commands.append)
    for compact in (True, False):
        with pytest.raises(FileExistsError):
            controls.ControlSocket(pytest.fail, compact=compact)
    assert commands == ["status", "show"]


def test_voice_editor_links_to_tests_and_action_practice_can_cancel(ready):
    d, _ = ready
    d.window.setProperty("commandIndex", 1)
    d.navigate.emit("Commands")
    QTest.qWait(45)
    click_control(d, "testPhrase")
    assert d.window.property("page") == "Calibration"
    assert d.window.property("calibrationIndex") == 1
    assert not d.session.armed and not d.devices.active
    click_control(d, "calibrateActions")
    click_control(d, "rehearse")
    assert item(d.window, "practice-arm").property("text") == "One command"
    click_control(d, "practice-arm")
    d.pump()
    assert d.session.armed and d.devices.mic_once
    click_control(d, "practiceCancel")
    assert not d.session.armed and not d.devices.mic


@pytest.mark.parametrize("source", ["gesture", "whistle"])
@pytest.mark.parametrize(
    "phrase,expected",
    [("close", "close"), ("type hello", "type"), ("say hello", "python")],
)
def test_sensitive_confirmation_uses_only_the_opted_in_input(
    ready, monkeypatch, source, phrase, expected
):
    from ambient.desktop import x11

    d, gaze = ready
    win = actuation.Window(1, 12345, (0, 0, 800, 600), (320, 280), (0, 0, 800, 600))
    monkeypatch.setattr(actuation, "current_window", lambda _: win)
    monkeypatch.setattr(x11, "type_text", lambda *_args, check_only: None)
    sent = []
    monkeypatch.setattr(
        actuation, "execute", lambda action, *_: sent.append(action["action"])
    )
    d.edit("level", 3)
    d.edit("hands.bindings.Open_Palm", "confirm")
    d.edit("desktop.whistle", True)
    d.edit("controls.falling", "confirm")
    d.edit("desktop.allow_close", True)
    d.edit("desktop.allow_typing", True)
    d.edit(f"desktop.allow_{source}_confirmation", True)
    d.phrase("say hello", "python", "", "", "print('hello')")
    d.devices.hands = True
    d.devices.mic = "Test mic"
    d.devices.mic_mode = "voice"
    d.session.enabled = True
    d.stateChanged.emit()

    def propose():
        now = gaze(10)
        serial, _ = d.session.arm(now, "hotkey")
        d.session.onset(now, now, serial)
        d.show(d.session.final(now, serial, phrase))
        d.refresh_live()
        assert d.live["sensitive"] and d.session.pending and not sent
        assert d.live["canWhistle"] == (source == "whistle")
        assert d.live["canGesture"] == (source == "gesture")
        assert bool(d.window.property("whistleHint")) == (source == "whistle")
        assert bool(d.window.property("handHint")) == (source == "gesture")

    def confirm(method):
        if method == "whistle":
            d.handle("whistle", (gaze(50), "fall", None))
        else:
            for hand in [None] * 2 + [Hand("left", "Open_Palm")] * 7:
                d.handle("hand", (gaze(100), [hand] if hand else []))

    propose()
    confirm("gesture" if source == "whistle" else "whistle")
    assert d.session.pending and not sent
    if expected != "python":
        win = replace(win, xid=777)
        confirm(source)
        assert not d.session.pending and not sent
        propose()
    confirm(source)
    assert not d.session.pending and sent == [expected]
    confirm(source)
    assert sent == [expected]


def test_whistles_show_live_progress_outcome_and_unassigned_tunes(ready, monkeypatch):
    d, gaze = ready
    d.edit("level", 3)
    d.edit("hands.bindings.Closed_Fist", "confirm")
    d.devices.hands = True
    d.edit("desktop.whistle", True)
    d.edit("whistle.mode", "both")
    d.edit("whistle.patterns.point", "down-up")
    d.action("whistle-mic")
    d.pump()
    click_control(d, "navCommands")
    click_control(d, "tabWhistles")

    def text(key):
        return item(d.window, key).property("text")

    assert "Preview" in text("whistleStatus")
    assert "Asks first" in text("melodyEffect-point")
    d.handle("whistle_progress", (gaze(100), ("down", 0.25)))
    d.pump()
    assert text("whistleMatch") == "Move pointer"
    assert "Next" in text("whistleOutcome")
    d.handle("whistle", (gaze(100), "down-up", None))
    d.pump()
    assert "Down · Up" in text("whistleMatch")
    assert "Preview only" in text("whistleOutcome")
    assert not d.session.pending

    sent = []
    monkeypatch.setattr(actuation, "execute", lambda a, *_: sent.append(a["action"]))
    d.session.enabled = True
    d.stateChanged.emit()
    d.handle("whistle", (gaze(100), "down-up", None))
    assert "Confirmation requested" in text("whistleOutcome")
    assert not sent and d.session.pending
    d.action("cancel")
    assert "Cancelled" in text("whistleOutcome")
    d.handle("whistle", (gaze(100), "down-up", None))
    assert d.session.pending
    gaze(80)
    d.action("confirm")
    assert sent == ["point"] and "Completed" in text("whistleOutcome")
    sent.clear()
    d.handle("whistle", (gaze(100), "down-up", None))
    for pose in [None] * 2 + [Hand("right", "Closed_Fist")] * 7:
        d.handle("hand", (gaze(100), [pose] if pose else []))
    assert sent == ["point"] and "Completed" in text("whistleOutcome")
    sent.clear()
    d.handle("whistle", (gaze(100), "down-up", None))
    assert d.session.pending
    gaze(d.session.router.settings.timing.confirm_ms + 1)
    d.pump()
    assert "Cancelled" in text("whistleOutcome") and not d.session.pending
    d.handle("whistle_unassigned", (gaze(100), "up-up"))
    assert "No matching command" in text("whistleOutcome")
    assert not d.session.pending and not sent
    assert "up-up" not in str(d.control("status"))
    item(d.window, "assignUnmatched").click()
    assert text("melodyDraft") == "Up · Up"
    d.action("mic-off")
    assert not d.whistles.latest and not sent


def test_safety_permissions_and_voice_timing_live_in_their_own_panes(ready):
    d, _ = ready
    d.window.resize(1060, 850)
    click_control(d, "navSettings")
    click_control(d, "tabSafety")
    for key in ("timing.arm_ms", "timing.confirm_ms", "timing.command_pause_ms"):
        with pytest.raises(AssertionError):
            item(d.window, key)
    for source in ("whistle", "gesture"):
        option = f"allow_{source}_confirmation"
        assert not d.state["options"][option]
        click_control(d, f"allow{source.capitalize()}Confirmation")
        assert d.session.options.can_confirm("type", source)
        assert not d.session.options.allow_typing
    click_control(d, "navCalibration")
    click_control(d, "calibrateVoice")
    for key in ("arm_ms", "confirm_ms", "command_pause_ms"):
        slider = item(d.window, "timing." + key)
        initial = d.state["timing"][key]
        slider.forceActiveFocus(Qt.TabFocusReason)
        QTest.keyClick(d.window, Qt.Key_Right)
        QTest.qWait(40)
        assert d.state["timing"][key] > initial
    assert not d.devices.mic


def test_control_prompt_fits_short_screen_with_all_permissions(ready):
    d, _ = ready
    d.window.resize(640, 360)
    d.phrase("save draft", "hotkey", "", "", "Ctrl+Shift+S")
    for key in (
        "whistle",
        "allow_typing",
        "allow_close",
        "allow_whistle_confirmation",
        "allow_gesture_confirmation",
    ):
        d.edit("desktop." + key, True)
    d.x11 = True
    d.stateChanged.emit()
    QTest.qWait(40)
    click_control(d, "control")
    notice = item(d.window, "controlPermissions").property("text")
    assert "whistle or gesture" in notice and "typing" in notice and "scripts" in notice
    button = item(d.window, "allowControl")
    corner = button.mapToScene(button.boundingRect().bottomRight())
    assert 0 < corner.x() <= d.window.width()
    assert 0 < corner.y() <= d.window.height()
    QTest.keyClick(d.window, Qt.Key_Escape)
    assert not d.session.enabled


def test_whistle_match_stays_visible_when_browsing_long_command_list(ready):
    d, _ = ready
    d.window.resize(700, 530)
    d.edit("whistle.mode", "both")
    d.whistles.starters(True)
    QTest.qWait(45)
    click_control(d, "navCommands")
    click_control(d, "tabWhistles")
    library = item(d.window, "whistleLibrary")
    library.setProperty(
        "contentY", library.property("contentHeight") - library.height()
    )
    d.whistles.heard("down-down-same-up-up", "point", "Preview only")
    QTest.qWait(55)
    outcome = item(d.window, "whistleOutcome")
    assert "Preview only" in outcome.property("text")
    y = outcome.mapToItem(library, outcome.boundingRect().bottomLeft()).y()
    assert y < 0 and library.property("contentY") > 100
    assert library.height() > 120
