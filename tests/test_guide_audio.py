"""Calibration instructions are local, interruptible and separate from replies."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from ambient.desktop import bridge
from ambient.desktop.preferences import Preferences
from ambient.feedback import tone
from tests.qt_helpers import item, mock_calibration, overlay
from tests.test_calibration import sample


@pytest.fixture
def guided(workspace, monkeypatch):
    d = workspace
    screen = mock_calibration(d)
    d.timer.stop()
    p = d.playback
    p.player = "/bin/cat"
    p.espeak = True
    p.changed.emit()
    messages = []
    clock = [1000]
    monkeypatch.setattr(bridge, "now_ms", lambda: clock[0])

    def speak(text, kind):
        messages.append((kind, text))
        p.begin(kind)

    def play(data, kind):
        messages.append((kind, data))
        p.begin(kind)

    monkeypatch.setattr(p, "speak", speak)
    monkeypatch.setattr(p, "play", play)

    def capture():
        g = d.guide
        p.stop()
        for clock[0] in range(g.ready, g.ready + 1000, 100):
            d.frame(clock[0], sample(g), "", None)
            if d.captured_dot:
                break
        assert d.captured_dot
        p.stop()
        clock[0] += bridge.CAPTURE_MS
        d.pump()

    return d, screen, messages, clock, capture


def test_audio_during_a_full_run_has_one_success_per_capture(guided):
    d, screen, messages, clock, capture = guided
    assert d.state["feedback"]["voice"] == "silent" and not d.state["options"]["cues"]
    d.edit("cues.style", "wood")
    d.edit("cues.volume", 50)
    d.action("calibrate")
    assert d.playback.kind == "guide" and "light" in messages[0][1]
    # Frames may fill the ring during the spoken prompt, never cut it off.
    g = d.guide
    for clock[0] in range(g.ready, g.ready + 2000, 50):
        d.frame(clock[0], sample(g), "", None)
    assert not g.samples and 0 < g.progress < 1
    d.playback.stop()
    clock[0] += 50
    d.frame(clock[0], sample(g), "", None)
    assert d.playback.kind == "guide-tap"
    d.frame(clock[0] + 5, sample(g), "", None)
    assert len(messages) == 2
    clock[0] += bridge.CAPTURE_MS
    d.pump()
    assert d.captured_dot
    d.playback.stop()
    d.pump()
    while d.guide:
        capture()
    assert d.proposal.checks[screen.name].precise(screen)
    assert [data for kind, data in messages if kind == "guide-tap"] == [
        tone("tap", 35, "wood")
    ] * 22
    lines = [text for kind, text in messages if kind == "guide"]
    assert all(
        any(word in line for line in lines)
        for word in ("left", "right", "chin", "filled dot", "complete")
    )
    assert len(lines) < 10
    d.action("discard")
    assert not d.playback.busy and not d.devices.active


def test_mute_before_and_during_capture_persists_and_repeats_current_prompt(guided):
    d, screen, messages, _, capture = guided
    item(d.window, "guideAudio").click()
    item(d.window, "newCalibration").click()
    QTest.qWait(40)
    assert not messages and not d.playback.busy
    capture()

    def key(code):
        QTest.keyClick(overlay("guide-" + screen.name), code)
        QTest.qWait(40)

    key(Qt.Key_M)
    assert d.playback.kind == "guide" and "left" in messages[-1][1]
    key(Qt.Key_P)
    assert d.guide.paused and not d.playback.busy
    key(Qt.Key_P)
    assert not d.guide.paused and d.playback.busy
    item(overlay("guide-" + screen.name), "guideAudio").click()
    assert not d.playback.busy
    assert not Preferences(
        d.prefs.path, d.screens
    ).router.settings.feedback.calibration_audio
    messages.clear()
    capture()
    key(Qt.Key_Backspace)
    key(Qt.Key_Escape)
    assert not messages and not d.guide and not d.playback.busy


def test_wait_for_sustained_loss_before_speaking_help(guided):
    d, _, messages, clock, _ = guided
    d.action("calibrate")
    d.playback.stop()
    clock[0] = d.guide.ready
    for age in [0, 300, 700, 1200, 1799, 1800]:
        clock[0] = d.guide.ready + age
        d.frame(clock[0], None, "Blink", None)
        d.pump()
        if age < 1800:
            assert len(messages) == 1
    assert "eyes" in messages[-1][1]
    d.action("cancel")
    assert not d.playback.busy and not d.guide


def test_missing_speech_still_allows_taps_and_failed_player_does_not_stall(guided):
    d, _, messages, _, capture = guided
    d.playback.espeak = False
    d.action("calibrate")
    assert not messages
    capture()
    assert messages == [("guide-tap", tone("tap", 70))]
    d.playback.begin("guide-tap")
    d.playback.guide_deadline = -1
    d.playback.tick()
    assert not d.playback.busy and d.playback.guide_problem
    capture()
    assert len(d.guide.samples) == 2 and len(messages) == 1
    d.action("stop")
    assert not d.guide and not d.playback.busy


@pytest.mark.parametrize(
    "x, y, first, next_screen",
    [
        (-1920, 0, "right", "left"),
        (1920, 0, "left", "right"),
        (0, -1080, "lower", "above"),
        (0, 1080, "upper", "below"),
    ],
)
def test_spoken_directions_match_screen_coordinates(x, y, first, next_screen):
    from ambient.desktop.mapping import Screen
    from ambient.desktop.tracking import Guide
    from tests.test_calibration import SCREEN, hold

    g = Guide([SCREEN, Screen("second", x, y, 1920, 1080)], 0)
    assert f"on the {first} screen" in g.prompt()
    while g.target[0] == SCREEN:
        hold(g)
    assert next_screen in g.prompt()


def test_only_current_sustained_head_correction_is_read(guided):
    from tests.test_calibration import observation

    d, screen, messages, clock, capture = guided
    d.action("calibrate")
    capture()
    g = d.guide
    assert g.step.pose == 1 and "center" in messages[-1][1]
    messages.clear()
    clock[0] = g.ready

    def feed(yaw, pitch=0, roll=0, frames=4):
        for _ in range(frames):
            f = observation(*screen.point(0.5, 0.5), (yaw, pitch, roll))
            d.frame(clock[0], f, "", None)
            d.pump()
            clock[0] += 100
        return d.guideState["hint"]

    # While the introduction is speaking, the user corrects the turn
    # but tilts their head too much. Do not queue the first correction.
    assert feed(-7) == "Try the other direction"
    assert not messages
    assert feed(5, roll=12, frames=2) == "Straighten your tilt"
    d.playback.stop()
    feed(5, roll=12, frames=1)
    assert not messages
    line = feed(5, roll=12, frames=1)
    assert messages == [("guide", line + ".")]
    d.playback.stop()
    feed(5, roll=12)
    assert len(messages) == 1
    for move in [(1,), (18,), (-7,), (5, 12)]:
        assert feed(*move) + "." == messages[-1][1]
        d.playback.stop()
    assert len(messages) == 5
    d.action("confirm-pose")
    assert messages[-1] == ("guide", "Look at the dot and hold still.")
    assert g.manual
    d.action("cancel")
    assert not d.playback.busy


def test_progress_cues_skip_turns_and_pairs_and_never_repeat_after_back(guided):
    d, _, messages, _, capture = guided
    d.action("calibrate")
    while not d.guide.cue:
        capture()
    assert d.guideState["cue"] == "Great!"
    assert "Return to your usual position" in messages[-1][1]
    d.action("back")
    capture()
    assert not d.guideState["cue"]
    while d.guide:
        if d.guide.cue:
            assert d.guide.cue == "Halfway there."
            assert len(d.guide.samples) >= len(d.guide.steps) / 2
            assert not d.guide.step.pair or d.guide.step.check
        capture()
    lines = " ".join(text for kind, text in messages if kind == "guide")
    for cue in ("Great!", "Halfway there."):
        assert lines.count(cue) == 1
    d.action("discard")
    d.action("check")
    messages.clear()
    while d.guide:
        assert not d.guide.cue
        capture()
    assert all("Halfway" not in text for kind, text in messages if kind == "guide")
