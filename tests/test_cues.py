"""Desktop cues, local sound selection and half-duplex previews."""

import io
import wave

import numpy as np
import pytest
from PySide6.QtCore import Qt, QUrl
from PySide6.QtTest import QTest

from ambient.config import STARTER, Config
from ambient.desktop.preferences import Preferences
from ambient.desktop.session import Result
from ambient.feedback import EVENTS, SOUNDS, STYLES, cue, tone
from tests.qt_helpers import click_control, fake_mic, item, mock_calibration


def samples(data):
    with wave.open(io.BytesIO(data)) as source:
        return np.frombuffer(source.readframes(source.getnframes()), "<i2")


def test_existing_cues_and_profile_overrides():
    config = Config(
        'cues.enabled.done=false\ncues.sounds.error="tap"\n'
        + 'profiles.quiet.cues.sounds.done="low"\n'
        + STARTER
    )
    legacy = Config("desktop.cues=true").select()[0].settings.cues
    for event, sound in (
        ("done", "armed"),
        ("confirm", "confirm"),
        ("cancel", "cancel"),
    ):
        assert legacy.active(event)
        assert cue(legacy.sound(event), legacy.volume) == tone(sound)
    assert not legacy.active("preview") and not legacy.active("error")
    settings = config.select("quiet")[0].settings
    assert settings.cues.sound("done") == "low"
    assert settings.cues.sound("error") == "tap"
    assert not settings.cues.active("done")
    assert not settings.desktop.cues
    assert Config(config.render("quiet")).select()[0].settings == settings


@pytest.mark.parametrize(
    "value",
    [
        "volume = 0",
        "volume = 101",
        'style = "unknown"',
        "sounds.done = []",
        'sounds.error = "unknown"',
        'sounds.done = "relative.wav"',
        'sounds.done = "https://example.com/file.wav"',
        'enabled.confirm = "true"',
        "enabled.unknown = true",
    ],
)
def test_cue_settings_are_validated(value):
    with pytest.raises(ValueError):
        Config("cues." + value)


@pytest.mark.parametrize("width", [1, 2, 3, 4])
def test_custom_wav_duration_channels_and_volume(tmp_path, width):
    path = tmp_path / "A sound.WAV"
    with wave.open(str(path), "wb") as out:
        out.setparams((2, width, 48000, 0, "NONE", "not compressed"))
        out.writeframes((b"\x10" * width + b"\x60" * width) * 4800)
    result = cue(str(path), 30)
    with wave.open(io.BytesIO(result)) as rendered:
        assert rendered.getparams()[:4] == (2, 2, 48000, 4800)
    assert 1649 <= np.abs(samples(result)).max() <= 1650
    assert samples(result)[0] != samples(result)[1]


def test_unusable_custom_sound(tmp_path):
    path = tmp_path / "sound.wav"
    with pytest.raises(ValueError, match="Cannot read"):
        cue(str(path), 50)
    unsupported = bytearray(tone("low"))
    unsupported[34:36] = (40).to_bytes(2, "little")
    for data in (b"not audio", tone("armed")[:-3], unsupported):
        path.write_bytes(data)
        with pytest.raises(ValueError, match="PCM"):
            cue(str(path), 50)
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        out.writeframes(bytes(2 * 8000 * 4))
    with pytest.raises(ValueError, match="3 seconds"):
        cue(str(path), 50)


def test_cue_panel_preview_choice_mute_and_volume(workspace, monkeypatch, tmp_path):
    d = workspace
    d.window.resize(1050, 820)
    p = d.playback
    p.player = "/bin/cat"
    p.espeak = False
    p.changed.emit()
    output = []
    monkeypatch.setattr(p, "play", lambda data, kind: output.append((data, kind)))
    click_control(d, "navSettings")
    click_control(d, "tabSound")
    click_control(d, "audioCues")
    d.show(Result("Done.", "done"))
    assert not output
    click_control(d, "cuePreview-done")
    assert output.pop() == (tone("armed"), "sample-done")
    click_control(d, "soundCues")
    d.show(Result("Done.", "done"))
    assert output.pop() == (tone("armed"), "cue")
    click_control(d, "cueEnabled-done")
    d.show(Result("Done.", "done"))
    assert not output
    picker = item(d.window, "cueSound-done")
    picker.forceActiveFocus()
    QTest.keyClick(d.window, Qt.Key_Down)
    QTest.qWait(30)
    d.edit("cues.volume", 25)
    click_control(d, "cuePreview-done")
    assert output.pop() == (tone("confirm", 25), "sample-done")
    click_control(d, "cueEnabled-done")
    p.chooseCue("done", QUrl("https://example.com/a.wav"))
    assert p.cue_problem
    path = tmp_path / "custom sound.wav"
    path.write_bytes(tone("cancel"))
    p.chooseCue("done", QUrl.fromLocalFile(str(path)))
    assert not p.cue_problem and picker.property("currentText") == path.name
    d.show(Result("Done.", "done"))
    assert output.pop() == (cue(str(path), 25), "cue")
    options = Preferences(d.prefs.path, d.screens).router.settings.cues
    assert options.sound("done") == str(path)
    path.unlink()
    d.show(Result("Done.", "done"))
    assert not output and path.name in p.cue_problem and not p.blocked
    assert not d.devices.active and not d.session.enabled


def test_extra_events_replies_and_cue_isolation(workspace, monkeypatch):
    d = workspace
    p = d.playback
    p.player = "/bin/cat"
    assert {e["key"] for e in p.events} == EVENTS.keys()
    assert {s["key"] for s in p.sounds} == SOUNDS.keys()
    audio = []
    monkeypatch.setattr(p, "play", lambda data, kind: audio.append(kind))
    monkeypatch.setattr(p, "speak", lambda text, kind: audio.append(kind))
    d.edit("desktop.cues", True)
    d.show(Result("Test", "preview"))
    d.show(Result("Test", "error"))
    assert not audio
    d.edit("cues.enabled.preview", True)
    d.edit("cues.enabled.error", True)
    d.show(Result("Test", "preview"))
    d.show(Result("Test", "error"))
    assert audio == ["cue", "cue"]
    d.edit("feedback.voice", "verbal")
    d.show(Result("Test", "preview"))
    assert audio == ["cue", "cue", "reply"]


def test_cue_preview_suspends_recognition_and_preserves_commands(
    workspace, monkeypatch
):
    d = workspace
    fake_mic(d, monkeypatch)
    mock_calibration(d)
    d.action("mic")
    d.pump()
    mic = d.devices.active["mic"]
    p = d.playback
    p.player = "/bin/cat"
    p.previewCue("cancel")
    assert mic.messages[-1] == "suspend" and p.blocked
    QTest.qWait(400)
    assert mic.messages[-1] == "resume" and not p.blocked
    d.action("arm")
    assert d.session.armed
    d.edit("cues.volume", 50)
    d.edit("desktop.cues", True)
    p.previewCue("confirm")
    assert d.session.armed and not p.blocked


def test_reset_cues_restores_inherited_sounds_and_leaves_master_alone(workspace):
    d = workspace
    d.edit("desktop.cues", True)
    d.edit("cues.style", "wood")
    d.edit("cues.volume", 55)
    d.edit("cues.sounds.cancel", "low")
    d.profile("desk", True)
    assert not d.state["customCues"]
    d.edit("cues.style", "mellow")
    d.edit("cues.volume", 87)
    d.edit("cues.enabled.confirm", False)
    d.edit("cues.sounds.cancel", "armed")
    click_control(d, "navSettings")
    click_control(d, "tabSound")
    click_control(d, "audioCues")
    item(d.window, "resetCues").click()
    QTest.qWait(50)
    assert d.state["cues"]["volume"] == 87
    click_control(d, "restoreCues")
    assert not d.state["customCues"]
    assert d.state["options"]["cues"]
    assert d.state["cues"] == {
        "volume": 55,
        "style": "wood",
        "enabled": {},
        "sounds": {"cancel": "low"},
    }
    d.profile("base", False)
    d.resetCues()
    assert d.state["cues"] == {
        "volume": 100,
        "style": "classic",
        "enabled": {},
        "sounds": {},
    }
    assert d.state["options"]["cues"]


def test_cancel_wav_picker_returns_to_same_sound(
    workspace, qt_app, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    d = workspace
    click_control(d, "navSettings")
    click_control(d, "tabSound")
    click_control(d, "audioCues")
    picker = item(d.window, "cueSound-done")
    before = picker.property("currentText")
    picker.forceActiveFocus(Qt.TabFocusReason)
    QTest.keyClick(d.window, Qt.Key_End)
    QTest.qWait(120)
    assert not d.window.property("canHide")
    dialog = qt_app.focusWindow()
    assert dialog is not None
    QTest.keyClick(dialog, Qt.Key_Escape)
    QTest.qWait(100)
    assert d.window.property("canHide")
    assert picker.property("currentText") == before
    assert not d.state["customCues"] and not d.devices.active


def test_all_cue_styles_are_distinct_bounded_and_leave_wavs_alone(tmp_path):
    assert set(STYLES) == {"classic", "mellow", "wood", "glass"}
    path = tmp_path / "custom.wav"
    path.write_bytes(tone("bounce"))
    assert len({cue(str(path), 45, style) for style in STYLES}) == 1
    rendered = set()
    for name in SOUNDS:
        for style in STYLES:
            pcm = samples(cue(name, 50, style))
            assert len(pcm) == len(samples(tone(name)))
            assert pcm[0] == pcm[-1] == 0
            assert 2500 < np.max(abs(pcm)) <= 2750
            assert np.sqrt(np.mean(pcm.astype(float) ** 2)) > 350
            rendered.add(pcm.tobytes())
    assert len(rendered) == len(SOUNDS) * len(STYLES)


def test_style_selection_previews_and_persists_without_enabling_cues(
    workspace, monkeypatch
):
    d = workspace
    p = d.playback
    p.player = "/bin/cat"
    p.changed.emit()
    played = []
    monkeypatch.setattr(p, "play", lambda data, kind: played.append((data, kind)))
    click_control(d, "navSettings")
    click_control(d, "tabSound")
    click_control(d, "audioCues")
    picker = item(d.window, "cueStyle")
    assert picker.property("currentText") == "Classic"
    picker.forceActiveFocus()
    QTest.keyClick(d.window, Qt.Key_End)
    QTest.qWait(45)
    assert picker.property("currentText") == "Glass"
    d.edit("cues.sounds.done", "bounce")
    item(d.window, "cuePreview-done").click()
    assert played == [(tone("bounce", style="glass"), "sample-done")]
    settings = Preferences(d.prefs.path, d.screens).router.settings
    assert settings.cues.style == "glass" and not settings.desktop.cues
