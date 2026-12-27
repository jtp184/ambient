"""Regression journeys for the second desktop alpha, without live sensors."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from ambient.config import Config
from ambient.desktop import actuation, bridge, workers
from ambient.desktop.playback import reply
from ambient.desktop.preferences import Preferences
from ambient.desktop.session import Session
from ambient.gestures import HAND_ACTIONS, Hand, identify, signature
from tests.qt_helpers import click_control, fake_mic, item, mock_calibration, overlay
from tests.test_desktop import POINT, SCREEN


def test_phrase_overrides_profiles_and_retired_preferences():
    config = Config("""
[notes]
continuous=true
[vocabulary.phrases]
"tea time" = "pause"
[vocabulary.enabled]
"point here" = false
"type" = false
[vocabulary.actions]
"focus here" = "workspace 3"
[profiles.game.vocabulary.enabled]
"tea time" = false
"point here" = true
""")
    base = config.select()[0].vocabulary
    game = config.select("game")[0].vocabulary
    assert not base.resolve("POINT  HERE!")
    assert not base.resolve("Type point here!")
    assert base.resolve("point") == {"action": "point"}
    assert base.resolve("tea time") == {"action": "pause"}
    assert not game.resolve("Tea time.")
    assert game.resolve("point here") == {"action": "point"}
    assert game.resolve("focus here") == {"action": "workspace", "argument": "3"}
    assert "[notes]" not in config.render()


@pytest.mark.parametrize(
    "text",
    [
        '[vocabulary.phrases]\nhello="reply"',
        '[vocabulary.enabled]\nhello="yes"',
        '[vocabulary.responses]\nhello="!"',
        '[vocabulary.responses]\nhello="' + "x" * 241 + '"',
        '[vocabulary.actions]\npause="type this"',
        "[hands.poses]\ntest=[1,2]",
        '[hands.bindings]\nVictory="type"',
        '[hands.bindings]\nOpen_Palm="not-an-action"',
        '[hands.bindings]\nPointing_Up="control"',
    ],
)
def test_invalid_command_edits(text):
    with pytest.raises(ValueError):
        Config(text)


def test_reply_only_and_completed_actions_speak_explicit_text(tmp_path, monkeypatch):
    monkeypatch.setattr(actuation, "current_window", lambda _: None)
    prefs = Preferences(tmp_path / "config.toml", [SCREEN])
    prefs.edit(
        {
            'vocabulary.phrases."hello there"': "reply",
            'vocabulary.responses."hello there"': "Good afternoon.",
            'vocabulary.responses."point here"': "Right there.",
        }
    )
    moves = []
    session = Session(prefs, lambda x, y: moves.append((x, y)), set)
    session.enabled = True
    session.observe(1000, POINT)

    def say(t, text):
        serial, _ = session.arm(t, "hotkey")
        session.onset(t, t, serial)
        return session.final(t + 10, serial, text)

    assert reply(say(1010, "Hello there.")) == "Good afternoon."
    assert not session.pending and not moves
    assert reply(say(1030, "point here")) == "Confirm pointer move."
    assert reply(session.confirm(1050)) == "Right there."
    assert moves == [(-680, 700)]
    say(1060, "point here")
    session.observe(1080, None)
    assert reply(session.confirm(1090)) == "Cancelled."


def test_voice_editor_toggles_and_overrides_installed_phrases(workspace):
    d = workspace
    d.window.resize(1120, 950)
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    click_control(d, "enable-point here")
    assert not d.session.router.vocabulary.resolve("point here")
    click_control(d, "enable-point here")
    click_control(d, "edit-point here")
    output = item(d.window, "phraseResponse")
    output.setProperty("text", "Pointer moved.")
    click_control(d, "savePhrase")
    assert d.session.router.vocabulary.responses["point here"] == "Pointer moved."
    item(d.window, "phraseWords").setProperty("text", "Take five")
    item(d.window, "phraseResponse").setProperty("text", "Time for tea.")
    picker = item(d.window, "phraseAction")
    picker.forceActiveFocus()
    QTest.keyClick(d.window, Qt.Key_End)
    click_control(d, "savePhrase")
    assert d.session.router.vocabulary.resolve("Take five!") == {"action": "reply"}
    assert d.phrase("Take five", "pause", "", "take five")
    assert d.session.router.vocabulary.resolve("take five") == {"action": "pause"}
    assert d.alias("phrases", "take five", "")
    assert not d.session.router.vocabulary.resolve("take five")


def test_phrase_words_change_atomically_in_one_app(workspace):
    d = workspace
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    assert d.selectPhraseApp("Editor")
    item(d.window, "edit-point here").click()
    words = item(d.window, "phraseWords")
    assert not words.property("readOnly")
    words.setProperty("text", "Focus here!")
    item(d.window, "savePhrase").click()
    assert d.session.router.vocabulary.for_app("editor").resolve("point here")
    assert not d.phrase("type this", "point", "", "point here")
    assert d.session.router.vocabulary.for_app("editor").resolve("point here")
    words.setProperty("text", "Aim there!")
    item(d.window, "phraseResponse").setProperty("text", "Right there.")
    item(d.window, "savePhrase").click()
    v = d.session.router.vocabulary
    assert v.resolve("point here") and not v.resolve("aim there")
    editor = v.for_app("Editor")
    assert not editor.resolve("point here")
    assert editor.resolve("aim there") == {"action": "point"}
    assert editor.responses["aim there"] == "Right there."
    d.enablePhrase("point here", True)
    d.enablePhrase("aim there", False)
    assert d.phrase("Move here", "point", "", "aim there")
    editor = d.session.router.vocabulary.for_app("editor")
    assert editor.resolve("point here")
    assert "move here" in editor.commands and not editor.resolve("move here")
    assert not d.phrase("Write", "type", "", "type")


def test_voice_calibration_never_routes_and_clears_on_navigation(
    workspace, monkeypatch
):
    d = workspace
    fake_mic(d, monkeypatch)
    d.devices.models["voice"] = "ready"
    d.stateChanged.emit()
    monkeypatch.setattr(actuation, "execute", lambda *_: pytest.fail("acted"))
    d.window.resize(1000, 800)
    QTest.qWait(80)
    click_control(d, "navCalibration")
    click_control(d, "calibrateVoice")
    click_control(d, "voiceTest")
    d.pump()
    worker = d.devices.active["mic"]
    assert worker.messages == [(0, d.voice_until)]
    assert not d.devices.camera and d.devices.testing
    d.handle("armed", (0,))
    d.handle("onset", (0, 0))
    d.handle("final", (0, 0, "close"))
    assert worker.closed and not d.session.pending
    assert d.voice_test["target"] == "close"
    assert "close" not in str(d.control("status"))
    click_control(d, "voiceTest")
    d.pump()
    d.handle("armed", (0,))
    click_control(d, "voiceTest")
    assert not d.voice_test and not d.devices.active
    click_control(d, "voiceTest")
    d.pump()
    worker = d.devices.active["mic"]
    click_control(d, "navWorkspace")
    assert worker.closed and not d.voice_test and not d.devices.active


def test_whistle_glide_proposes_then_separate_whistle_confirms(workspace, monkeypatch):
    d = workspace
    fake_mic(d, monkeypatch)
    clock = SimpleNamespace(now=10000)
    monkeypatch.setattr(bridge, "now_ms", lambda: clock.now)
    s = mock_calibration(d)
    d.edit("desktop.whistle", True)
    d.edit("controls.rising", "point")
    d.edit("controls.falling", "confirm")
    d.action("use-whistles")
    d.pump()
    moves = []
    d.session.warp = lambda x, y: moves.append((x, y))
    d.session.enabled = True

    def signal(t, pattern, x=320):
        clock.now = t
        d.session.observe(t, replace(POINT, ms=t, screen=s, x=x, y=200))
        d.handle("whistle", (t, pattern, None))

    signal(10500, "rise")
    assert d.session.pending and not moves
    signal(10500, "fall")
    assert d.session.pending and not moves
    signal(11100, "fall")
    assert moves == [(320, 200)] and not d.session.pending
    signal(11800, "rise")
    signal(12500, "fall", 640)
    assert len(moves) == 1 and not d.session.pending
    d.edit("desktop.confirm_whistle", False)
    d.session.warp = lambda x, y: moves.append((x, y))
    d.session.enabled = True
    signal(13100, "rise")
    assert len(moves) == 2 and not d.session.pending


def test_pose_template_and_hand_worker_classification():
    points = [(i * 0.02, i**2 * 0.001, i * 0.01) for i in range(21)]
    shape = signature(points)
    assert (
        shape
        and identify(
            "Unknown",
            signature([(-2 * x, 2 * y + 1, 2 * z) for x, y, z in points]),
            {"OK": shape},
        )
        == "OK"
    )
    assert identify("Open_Palm", shape, {"OK": shape}) == "OK"
    assert identify("Unknown", shape, {"OK": shape, "other": shape}) == "Unknown"
    assert not signature([(0, 0, 0)] * 21)
    landmarks = [SimpleNamespace(x=x, y=y, z=z) for x, y, z in points]
    result = SimpleNamespace(
        gestures=[[SimpleNamespace(category_name="None", score=1)]],
        handedness=[[SimpleNamespace(category_name="Left", score=1)]],
        hand_landmarks=[landmarks],
        hand_world_landmarks=[landmarks],
    )
    (hand,) = workers.hand_sample(result, 2)
    assert hand.label == "Unknown" and hand.wire[0] == [2, 0] and hand.shape == shape
    assert hand.side == "left"


def test_custom_hand_record_hold_release_and_cancel(workspace, monkeypatch):
    d = workspace
    clock = SimpleNamespace(now=10000)
    monkeypatch.setattr(bridge, "now_ms", lambda: clock.now)
    monkeypatch.setattr(actuation, "execute", lambda *_: pytest.fail("acted"))
    s = mock_calibration(d)
    d.devices.models["hands"] = "ready"
    d.edit("level", 3)
    d.devices.hands = True
    d.stateChanged.emit()
    click_control(d, "calibrateHands")
    click_control(d, "previewHands")
    assert d.hands.testing and not d.can_request
    item(d.window, "capturePose").click()
    shape = signature([(i * 0.02, i**2 * 0.001, i * 0.01) for i in range(21)])

    def hand(label):
        clock.now += 100
        d.session.observe(
            clock.now, replace(POINT, ms=clock.now, x=250, y=180, screen=s)
        )
        d.handle(
            "hand",
            (
                clock.now,
                []
                if label == "None"
                else [
                    Hand(
                        "left",
                        label,
                        [[i / 22, i / 30] for i in range(21)],
                        shape if label == "Unknown" else [],
                    )
                ],
            ),
        )

    for _ in range(7):
        hand("Unknown")
    assert d.hands.preview["captured"] and not d.session.pending
    assert item(d.window, "handWire").isVisible()
    item(d.window, "poseName").setProperty("text", "Three")
    item(d.window, "poseAction").setProperty(
        "currentIndex", HAND_ACTIONS.index("point")
    )
    item(d.window, "savePose").click()
    assert d.session.bindings["Three"] == "point"
    click_control(d, "navCommands")
    assert not d.hands.testing and d.can_request
    click_control(d, "tabHands")
    assert item(d.window, "gesture-Three").property("currentText") == "Move pointer"
    d.action("rehearse")
    for label in ["None"] * 2 + ["Unknown"] * 7:
        hand(label)
    assert d.session.pending
    for label in ["None"] * 2 + ["Open_Palm"] * 6:
        hand(label)
    assert d.session.pending
    hand("Open_Palm")
    assert not d.session.pending
    for _ in range(10):
        hand("Unknown")
    assert not d.session.pending
    d.hands.bind("Three", "")
    assert "Three" not in d.session.bindings


def test_tour_is_replayable_and_keeps_inputs_closed(workspace):
    d = workspace
    click_control(d, "navSettings")
    click_control(d, "tabAppearance")
    click_control(d, "restartTour")
    item(d.window, "tour-tabDevices")
    for page, key, tab, highlight in (
        ("Workspace", "", 0, ""),
        ("Calibration", "calibrationIndex", 0, "calibrateGaze"),
        ("Calibration", "calibrationIndex", 5, "calibrateActions"),
        ("Commands", "commandIndex", 1, "tabVoice"),
        ("Settings", "settingsIndex", 2, "tabSafety"),
    ):
        click_control(d, "nextTour")
        assert d.window.property("page") == page
        if key:
            assert d.window.property(key) == tab
            item(d.window, "tour-" + highlight)
        assert not d.devices.active and not d.session.enabled
    click_control(d, "nextTour")
    assert d.window.property("page") == "Settings"
    assert (bridge.data_path() / "tour-complete").is_file()
    assert d.window.property("settingsIndex") == 0
    click_control(d, "tabAppearance")
    click_control(d, "restartTour")
    click_control(d, "skipTour")
    assert not d.window.property("touring")
    assert not d.devices.active and not d.prefs.path.exists()


@pytest.mark.parametrize("workspace", ["first-visit"], indirect=True)
def test_first_launch_tour_back_resume_escape_in_a_small_panel(workspace):
    d = workspace
    d.window.resize(683, 384)
    QTest.qWait(40)
    assert d.window.property("page") == "Settings" and d.window.property("touring")
    click_control(d, "nextTour")
    click_control(d, "nextTour")
    click_control(d, "backTour")
    assert d.window.property("page") == "Workspace"
    click_control(d, "navSettings")
    assert item(d.window, "nextTour").property("text") == "Resume"
    click_control(d, "nextTour")
    assert d.window.property("page") == "Workspace"
    QTest.keyClick(d.window, Qt.Key_Escape)
    assert not d.window.property("touring")
    assert (bridge.data_path() / "tour-complete").is_file()
    assert not d.devices.active and not d.prefs.path.exists()


def test_dock_free_position_persists_and_expansion_fits(workspace):
    d = workspace
    d.action("hide")
    dock = overlay("dock")
    item(dock, "dockGrip")
    s = d.screens[0]
    d.moveDock(s.name, 143, 390)
    QTest.qWait(60)
    assert (dock.x(), dock.y()) == (143, 390)
    item(dock, "dockExpand").click()
    QTest.qWait(30)
    assert s.contains(dock.x() + dock.width() - 1, dock.y() + dock.height() - 1)
    d.action("show")
    d.action("hide")
    assert dock.y() == 390
    saved = Preferences(d.prefs.path, d.screens).router.settings.appearance
    assert (saved.dock_position, saved.dock_x, saved.dock_y) == ("free", 143, 390)


@pytest.mark.parametrize(
    "width,height",
    [(480, 340), (540, 960), (683, 384), (700, 530), (1280, 720), (3440, 1440)],
)
def test_balanced_panel_and_access_to_input_tabs(workspace, width, height):
    d = workspace
    d.window.resize(width, height)
    QTest.qWait(70)
    panel = item(d.window, "panel")
    center = panel.mapToScene(panel.boundingRect().center())
    assert center.x() == pytest.approx(width / 2, abs=0.5)
    assert center.y() == pytest.approx(height / 2, abs=0.5)
    assert panel.height() * panel.scale() == pytest.approx(height)
    assert panel.width() * panel.scale() <= width + 0.5
    if width >= 3000:
        assert panel.scale() > 1
    click_control(d, "navCalibration")
    for label in ("Gaze", "Voice", "Whistles", "Hands", "Keyboard", "Actions"):
        click_control(d, "calibrate" + label)
    assert d.window.property("calibrationIndex") == d.window.property("actionsTab")
    assert not d.devices.active


def test_calibration_input_tabs_do_not_start_capture(workspace):
    d = workspace
    d.window.resize(700, 530)
    d.devices.models.update(voice="ready", hands="ready")
    d.stateChanged.emit()
    for index, label in enumerate(("Voice", "Whistles", "Hands"), 1):
        click_control(d, "navCalibration")
        click_control(d, "calibrate" + label)
        assert d.window.property("page") == "Calibration"
        assert d.window.property("calibrationIndex") == index
        assert not d.devices.active and not d.session.enabled


def test_marker_modes_and_sound_settings_preserve_existing_preferences(workspace):
    d = workspace
    d.window.resize(1112, 850)
    QTest.qWait(40)
    click_control(d, "navSettings")
    click_control(d, "tabTracking")
    marker = item(d.window, "markerMode")
    for key, show, requests in (
        (Qt.Key_Down, True, True),
        (Qt.Key_End, False, True),
        (Qt.Key_Home, True, False),
    ):
        marker.forceActiveFocus()
        QTest.keyClick(d.window, key)
        QTest.qWait(30)
        settings = Preferences(d.prefs.path, d.screens).router.settings
        assert settings.desktop.show_marker == show
        assert settings.appearance.marker_on_demand == requests
    click_control(d, "tabSafety")
    click_control(d, "confirmWhistle")
    assert not d.state["whistleConfirm"]
    click_control(d, "tabSound")
    click_control(d, "audioCues")
    before = d.state["options"]["cues"]
    click_control(d, "soundCues")
    assert d.state["options"]["cues"] != before
    click_control(d, "navCalibration")
    click_control(d, "calibrateKeyboard")
    item(d.window, "detectedKey")
    click_control(d, "navCommands")
    click_control(d, "tabKeyboard")
    assert d.window.property("page") == "Commands"
    item(d.window, "keyModifiers")
    assert not d.devices.active and not d.session.enabled


def test_shortcut_check_lights_up_locally(workspace):
    d = workspace
    d.window.requestActivate()
    assert QTest.qWaitForWindowActive(d.window)
    click_control(d, "navCalibration")
    click_control(d, "calibrateKeyboard")
    QTest.keyClick(d.window, Qt.Key_G, Qt.ControlModifier | Qt.AltModifier)
    QTest.qWait(40)
    assert "Move pointer" in item(d.window, "detectedKey").property("text")
    assert not d.session.pending and not d.devices.active


@pytest.mark.parametrize(
    "mode,pattern,key",
    [
        ("glides", "rise", "controls.rising"),
        ("bends", "dip", "whistle.dip"),
        ("melodies", "down-up", "whistle.patterns.confirm"),
    ],
)
def test_audio_recognizes_confirm_after_release_only(mode, pattern, key):
    import numpy as np

    from ambient.audio import SIZE
    from ambient.config import change
    from ambient.desktop.speech import SpeechInput
    from ambient.desktop.whistles import example

    settings = (
        Config(
            change(
                "",
                None,
                [
                    "desktop.whistle=true",
                    f'whistle.mode="{mode}"',
                    f'{key}="{pattern if mode == "melodies" else "confirm"}"',
                ],
                [],
            )
        )
        .select()[0]
        .settings
    )
    mic = SpeechInput(None, None, settings)
    sound = example(pattern, settings.whistle)
    samples = np.pad(sound, (0, 30 * SIZE)).reshape(-1, SIZE)
    events = [
        event for i, frame in enumerate(samples) if (event := mic.push(i * 32, frame))
    ]
    assert len(events) == 1 and events[0][0] == "whistle"
    assert settings.whistle.meaning(events[0][2], settings.controls) == "confirm"
    if mode != "glides":
        assert events[0][1] >= len(sound) // SIZE * 32


def test_whistle_and_hands_cannot_confirm_close_by_default(workspace, monkeypatch):
    d = workspace
    clock = SimpleNamespace(now=1000)
    monkeypatch.setattr(bridge, "now_ms", lambda: clock.now)
    s = mock_calibration(d)
    window = actuation.Window(1, 2, (0, 0, 800, 600), (220, 120), (0, 0, 800, 600))
    monkeypatch.setattr(actuation, "current_window", lambda _: window)
    monkeypatch.setattr(actuation, "execute", lambda *_: pytest.fail("acted"))
    d.edit("desktop.allow_close", True)
    d.edit("desktop.whistle", True)
    d.edit("controls.rising", "confirm")
    d.edit("level", 3)
    d.edit("hands.bindings.Closed_Fist", "confirm")
    d.session.enabled = True
    d.devices.mic = "Test mic"
    d.devices.mic_mode = "voice"
    d.devices.hands = True
    d.session.observe(1000, replace(POINT, screen=s, x=220, y=120))
    serial, _ = d.session.arm(1000, "hotkey")
    d.session.onset(1000, 1000, serial)
    d.show(d.session.final(1000, serial, "close"))
    pending = d.session.pending
    assert pending
    for label in ["None"] * 2 + ["Closed_Fist"] * 8:
        clock.now += 100
        d.session.observe(
            clock.now, replace(POINT, screen=s, x=220, y=120, ms=clock.now)
        )
        d.handle("hand", (clock.now, [] if label == "None" else [Hand("right", label)]))
    d.handle("whistle", (clock.now, "rise", None))
    assert d.session.pending is pending


def test_lens_projection_stays_in_its_last_pixel():
    from ambient.desktop.session import Lens

    screen = SCREEN
    edge = (screen.x + screen.width - 1, screen.y + screen.height - 1)
    point = replace(POINT, x=edge[0], y=edge[1])
    lens = Lens.around(point)
    projected = lens.project(point)
    assert (round(projected.x), round(projected.y)) == edge
    nested = Lens.around(projected, lens).project(point)
    assert (round(nested.x), round(nested.y)) == edge


def test_display_nicknames_make_individually_switchable_phrases(workspace):
    d = workspace
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    item(d.window, "showNicknames").click()
    item(d.window, "alias").setProperty("text", "Big screen")
    item(d.window, "addAlias").click()
    d.enablePhrase("focus big screen", False)
    vocabulary = d.session.router.vocabulary
    assert not vocabulary.resolve("Focus big screen")
    assert vocabulary.resolve("focus the big screen")["action"] == "focus"
    assert vocabulary.resolve("move this to big screen")["action"] == "move"


def test_phrases_follow_app_at_onset_and_keep_permissions(tmp_path, monkeypatch):
    window = actuation.Window(
        1, 2, (0, 0, 800, 600), (220, 120), (0, 0, 800, 600), "editor"
    )
    monkeypatch.setattr(actuation, "current_window", lambda p: window)
    monkeypatch.setattr(actuation, "execute", lambda *_: pytest.fail("acted"))
    prefs = Preferences(tmp_path / "config.toml", [SCREEN])
    prefs.edit(
        {
            'vocabulary.applications.editor.enabled."point here"': False,
            'vocabulary.applications.editor.phrases."go home"': "point",
            "vocabulary.applications.editor.actions.play": "close",
            'vocabulary.applications.editor.responses."go home"': "Welcome back.",
        }
    )
    session = Session(prefs, lambda *_: pytest.fail("moved"), set)
    session.enabled = True
    session.observe(POINT.ms, POINT)

    def say(t, words):
        serial, _ = session.arm(t, "hotkey")
        session.onset(t, t, serial)
        return session.final(t + 1, serial, words)

    assert say(1010, "point here").kind == "cancel"
    assert "locked" in say(1020, "play").message
    assert say(1030, "go home").kind == "confirm"
    window = replace(window, xid=3, application="reader")
    assert session.confirm(1040).kind == "cancel"
    assert say(1050, "go home").kind == "cancel"
    assert say(1060, "point here").kind == "confirm"


def test_app_phrase_editor_overrides_and_restores(workspace, monkeypatch):
    d = workspace
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    item(d.window, "editNewApp").click()
    item(d.window, "editAppClass").setProperty("text", "Fox.Browser")
    item(d.window, "editChooseApp").click()
    assert d.state["phraseApp"] == "fox.browser"
    item(d.window, "enable-point here").click()
    v = d.session.router.vocabulary
    assert not v.for_app("FOX.Browser").resolve("point here")
    assert v.resolve("point here")
    item(d.window, "reset-point here").click()
    assert d.session.router.vocabulary.for_app("fox.browser").resolve("point here")
    assert d.phrase("Play", "reply", "Not during work.", "play")
    assert d.phrase("Tea time", "pause", "Enjoy your break.", "")
    assert d.selectPhraseApp("")
    assert d.session.router.vocabulary.resolve("play") == {"action": "play"}
    assert not d.session.router.vocabulary.resolve("Tea time")
    assert d.selectPhraseApp("fox.browser")
    v = d.session.router.vocabulary.for_app("fox.browser")
    assert v.resolve("play") == {"action": "reply"} and v.resolve("Tea time")
    assert d.alias("phrases", "tea time", "")
    assert not d.session.router.vocabulary.for_app("fox.browser").resolve("Tea time")
    monkeypatch.setattr(
        actuation,
        "i3",
        lambda _: {
            "nodes": [
                {
                    "window": 29335,
                    "window_properties": {"class": "Editor", "title": "Private"},
                },
                {"window": 29336, "window_properties": {"class": "Editor"}},
                {"window": 29337, "window_properties": None},
            ]
        },
    )
    d.scanApps()
    assert d.state["phraseApps"] == ["editor", "fox.browser"]
    assert "Private" not in str(d.state)


def test_voice_calibration_detects_mismatch_and_application_scope(
    workspace, monkeypatch
):
    d = workspace
    fake_mic(d, monkeypatch)
    d.devices.models["voice"] = "ready"
    assert d.selectPhraseApp("Sample")
    d.enablePhrase("point here", False)
    click_control(d, "navCalibration")
    click_control(d, "calibrateVoice")
    click_control(d, "voiceTest")
    d.pump()
    d.handle("final", (0, 0, "Point here."))
    assert "disabled" in item(d.window, "voiceMatch").property("text")
    assert d.selectPhraseApp("")
    assert not d.voice_test
    click_control(d, "voiceTest")
    d.pump()
    d.handle("final", (0, 0, "Focus here."))
    assert "Different phrase" in item(d.window, "voiceMatch").property("text")
    assert not d.session.pending and not d.devices.active


def test_phrase_editor_keeps_action_while_enabling_replies(workspace):
    d = workspace
    d.playback.player = "/bin/cat"
    d.playback.espeak = True
    d.playback.changed.emit()
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    picker = item(d.window, "phraseAction")
    picker.forceActiveFocus()
    QTest.keyClick(d.window, Qt.Key_End)
    assert picker.property("currentText") == "Reply only"
    click_control(d, "phraseReplies")
    assert d.window.property("page") == "Settings"
    click_control(d, "spokenReplies")
    assert d.state["feedback"]["voice"] == "verbal"
    click_control(d, "navCommands")
    assert picker.property("currentText") == "Reply only"
    item(d.window, "phraseWords").setProperty("text", "Hello   friend!")
    item(d.window, "phraseResponse").setProperty("text", "A pleasant day.")
    item(d.window, "savePhrase").click()
    assert item(d.window, "searchPhrases").property("text") == "hello friend"
    assert d.session.router.vocabulary.resolve("Hello friend") == {"action": "reply"}


def test_expanded_dock_keeps_grip_under_pointer_when_it_flips(workspace):
    d = workspace
    d.action("hide")
    dock = overlay("dock")
    screen = d.screens[0]
    d.moveDock(screen.name, 80, screen.height - 72)
    item(dock, "dockExpand").click()
    QTest.qWait(50)
    grip = item(dock, "dockGrip")

    def handle():
        return grip.mapToScene(grip.boundingRect().center()).toPoint()

    for y in [50, screen.height - 50]:
        target = QPoint(screen.x + 173, screen.y + y)
        QTest.mousePress(dock, Qt.LeftButton, Qt.NoModifier, handle())
        QTest.mouseMove(dock, target - dock.position())
        QTest.qWait(50)
        QTest.mouseRelease(dock, Qt.LeftButton, Qt.NoModifier, target - dock.position())
        QTest.qWait(50)
        assert dock.position() + handle() == target
        assert d.prefs.router.settings.appearance.dock_y == y - 22
