"""The optional full-frame mirror never owns a device or a command."""

import sys
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QSize
from PySide6.QtTest import QTest

from ambient.desktop import bridge, workers
from ambient.desktop.spectrum import Spectrum
from tests.qt_helpers import StubWorker, click_control, item, mock_calibration
from tests.test_desktop import POINT
from tests.test_hands import result
from tests.test_speech import ACTIVE, Microphone, phrase


def test_workspace_receives_matched_eyes_and_hands_at_ten_hz_only_when_visible(
    monkeypatch,
):
    frame = np.zeros((90, 160, 3), np.uint8)
    times = iter(range(0, 251, 50))
    monkeypatch.setattr(workers, "now_ms", lambda: next(times))
    messages, commands = [], []
    features = (0, 0, 0, 0, 0.5, 0.5, 0.2, 90)

    def send(msg):
        messages.append(msg)
        if msg[0] == "hand":
            if msg[1] == 0:
                commands.append(("workspace", 23))
            elif msg[1] == 150:
                commands.append(("workspace", 0))
            elif msg[1] == 250:
                commands.append("stop")

    def recognize(image, ms):
        assert image.numpy_view().shape == frame.shape
        frame[:] = (10, 30, ms)
        return result(("Right", "Open_Palm", 1)) if ms == 50 else result()

    def face(rgb):
        assert rgb.shape == (90, 90, 3)
        return (features, "") if rgb[0, 0, 0] != 100 else (None, "Blink")

    workers.stream_camera(
        SimpleNamespace(
            send=send, poll=lambda: bool(commands), recv=lambda: commands.pop(0)
        ),
        SimpleNamespace(grab=lambda: True, retrieve=lambda: (True, frame.copy())),
        {"id": "cam"},
        20,
        face,
        SimpleNamespace(recognize_for_video=recognize),
        "center",
    )
    assert len([m for m in messages if m[0] == "hand"]) == 6
    assert len([m for m in messages if m[0] == "frame" and m[-1] is None]) == 6
    first, second = [m for m in messages if m[0] == "workspace"]
    assert first[1:3] == (23, 50) and second[1:3] == (23, 150)
    assert first[3] == (160, 90, bytes((0, 30, 10)) * (90 * 160))
    assert second[3][2] == bytes((100, 30, 10)) * (90 * 160)
    assert first[4][0] == pytest.approx((0.5, 0.4))
    assert first[4][1] == pytest.approx((0.5, 0.6))
    ((side, wire),) = first[5]
    assert side == "right" and len(wire) == 21
    assert wire[1] == pytest.approx((0.98 * 160 / 90, 0.001))
    assert second[4:] == ([], [])


@pytest.mark.parametrize("rate", [16000, 44100, 48000])
def test_spectrum_uses_native_rate_and_fixed_scale_but_never_exposes_samples(rate):
    block = round(rate * 0.032)
    spectrum = Spectrum(rate, block, 12)
    tone = np.sin(2 * np.pi * 1530 * np.arange(block) / rate).reshape(-1, 1)
    for constant in [0, 0.4, np.nan]:
        quiet, hz = spectrum.measure(np.full_like(tone, constant))
        assert not hz and not any(quiet)
    low, _ = spectrum.measure(0.01 * tone)
    loud, hz = spectrum.measure(0.35 * tone)
    assert hz == pytest.approx(1530, abs=1)
    for freq in (710, 1320, 1326, 1333, 2208, 4100):
        note = 0.2 * np.sin(2 * np.pi * freq * np.arange(block) / rate)
        _, peak = spectrum.measure(note)
        assert peak == pytest.approx(freq, abs=1)
    assert len(quiet) == len(low) == len(loud) <= 48
    assert 0 < max(low) < max(loud) <= 1
    speech, hz = spectrum.measure(np.random.default_rng(3).normal(0, 0.15, block))
    assert not hz and sum(v > 0.1 for v in speech) > 10


def test_showing_and_hiding_spectrum_mid_whistle_preserves_detection(monkeypatch):
    class Scheduled(Microphone):
        def poll(self):
            return len(self.data) in commands or not self.data

        def recv(self):
            return commands.pop(len(self.data), "stop")

    mic = Scheduled(phrase([1400, 1700, 1450], np.random.default_rng(21)), 16000)
    n = len(mic.data)
    commands = {n - 6: ("spectrum", 5), n - 16: ("spectrum", 0)}
    monkeypatch.setitem(sys.modules, "sounddevice", mic)
    monkeypatch.setattr(workers, "now_ms", lambda: 1000 + (n - len(mic.data)) * 32)
    workers.mic(mic, None, ACTIVE, "whistle")
    assert mic.closed and not commands
    assert [e[2:] for e in mic.events if e[0] == "whistle"] == [("up-down", None)]
    updates = [e for e in mic.events if e[0] == "spectrum"]
    assert len(updates) == 5
    for _, serial, stamp, bands, hz in updates:
        assert serial == 5 and 1000 + 6 * 32 < stamp <= 1000 + 16 * 32
        assert len(bands) <= 48 and all(0 <= v <= 1 for v in bands)


def test_spectrum_changes_preserve_an_armed_utterance_at_44100_hz(monkeypatch):
    from ambient.audio import Endpoint
    from ambient.desktop.speech import SpeechInput

    class Voice:
        def reset(self):
            pass

        def __call__(self, frame):
            return float(np.abs(frame).mean() > 0.02)

    rate = 44100
    block = round(rate * 0.032)
    samples = np.zeros(31 * block, dtype="f")
    samples[3 * block : 18 * block] = np.random.default_rng(7).normal(
        0, 0.2, 15 * block
    )

    def run(commands):
        mic = Microphone(samples, rate)
        mic.poll = lambda: len(mic.data) in commands or not mic.data
        mic.recv = lambda: commands.pop(len(mic.data), "stop")
        monkeypatch.setitem(sys.modules, "sounddevice", mic)
        monkeypatch.setattr(workers, "now_ms", lambda: 2000 - len(mic.data) * 32)
        decoded = []

        def decode(data):
            decoded.append(data)
            return "point here"

        audio = SpeechInput(Endpoint(Voice(), quiet=3), decode)
        workers.stream_microphone(mic, "default", audio)
        assert mic.closed and not commands and len(decoded) == 1
        return [e for e in mic.events if e[0] != "spectrum"], decoded[0]

    baseline, plain = run({31: (7, 5000)})
    events, shown = run({31: (7, 5000), 23: ("spectrum", 5), 17: ("spectrum", 0)})
    assert events == baseline
    assert [e[0] for e in events if e[0] in ("armed", "onset", "final")] == [
        "armed",
        "onset",
        "final",
    ]
    np.testing.assert_array_equal(plain, shown)


def test_view_toggle_never_starts_devices_or_redirects_an_uncalibrated_camera(
    workspace, monkeypatch
):
    d = workspace
    cam = {"id": "test", "path": "/dev/video0", "label": "Example"}
    monkeypatch.setattr(workers, "cameras", lambda: [cam])
    worker = StubWorker(("camera", "test", 1920, 1080, "center"))
    monkeypatch.setattr(workers, "Worker", lambda *_: worker)
    d.devices.models["gaze"] = "ready"
    d.detectCameras()
    click_control(d, "workspaceCamera")
    assert not d.devices.active and d.workspace.visible
    assert item(d.window, "inputActivity").property("text") == "Mic off"
    click_control(d, "cameraDock")
    d.pump()
    d.timer.stop()
    assert d.workspace.video and not d.workspace.audio
    assert not d.mirror and d.window.property("page") == "Workspace"
    assert worker.messages[-1] == ("workspace", d.workspace.video)
    click_control(d, "next")
    assert not d.workspace.visible and d.mirror
    assert worker.messages[-1] == "preview"
    item(d.window, "gazeIntro")
    click_control(d, "navWorkspace")
    assert d.workspace.visible and not d.mirror
    click_control(d, "workspaceMonitors")
    assert worker.messages[-1] == ("workspace", 0)
    assert d.devices.camera and not d.devices.mic


def test_live_preview_is_synchronized_and_discards_hidden_stale_or_blocked_data(
    workspace, monkeypatch
):
    d = workspace
    screen = mock_calibration(d)
    d.timer.stop()
    now = 5000
    monkeypatch.setattr(bridge, "now_ms", lambda: now)
    d.devices.active["camera"] = cam = StubWorker()
    d.devices.active["mic"] = mic = StubWorker()
    d.devices.hands = True
    d.devices.mic = "Example"
    d.devices.mic_mode = "voice"
    d.stateChanged.emit()
    click_control(d, "navWorkspace")
    assert not mic.messages and not cam.messages
    click_control(d, "workspaceCamera")
    view = d.workspace
    video, audio = view.video, view.audio
    assert cam.messages == [("workspace", video)]
    assert mic.messages == [("spectrum", audio)]
    image = (320, 180, bytes((15, 30, 45)) * 320 * 180)
    eyes = [[0.58, 0.4], [0.42, 0.4]]
    wire = [[0.3, 0.2]] * 21

    def feed(stamp):
        d.handle("workspace", (video, stamp, image, eyes, [("left", wire)]))
        d.handle("spectrum", (audio, stamp, [0.2, 0.6, 0.2], 1469))

    feed(now - 400)
    feed(now + 5)
    assert not view.frame and not view.sound
    feed(now)
    d.tracker.point = replace(POINT, ms=now, screen=screen, x=350, y=280)
    d.refresh_live()
    QTest.qWait(40)
    assert view.frame["eyes"] == eyes and view.frame["panels"]["left"]["wire"] == wire
    assert item(d.window, "peakFrequency").property("text") == "1469 Hz"
    assert item(d.window, "workspaceHand-left").property("detected")
    assert not item(d.window, "workspaceHand-right").property("detected")
    mirror = item(d.window, "workspacePhoto")
    eye = item(d.window, "eyeMarker0")
    assert eye.x() + eye.width() / 2 == pytest.approx(
        0.58 * mirror.property("paintedWidth")
    )
    assert eye.y() + eye.height() / 2 == pytest.approx(
        0.4 * mirror.property("paintedHeight")
    )
    assert item(d.window, "workspaceReticle").property("progress") == 1
    activity = item(d.window, "inputActivity")
    d.session.observe(now, d.tracker.point)
    monkeypatch.setattr(bridge.actuation, "current_window", lambda _: None)
    d.arm("hotkey")
    d.handle("armed", (d.session.serial,))
    d.refresh_live()
    assert activity.property("text").startswith("Speak now")
    d.handle("onset", (now, d.session.serial))
    d.refresh_live()
    assert activity.property("text") == "Listening…"
    d.cancel()
    d.refresh_live()
    version = view.frame["version"]
    now += 351
    view.expire(now)
    assert not view.frame and not view.sound and d.images.workspace is None
    feed(now)
    assert view.frame["version"] != version
    assert d.images.requestImage(f"workspace/{version}", QSize(), QSize()).isNull()
    d.playback.begin("cue")
    assert not view.sound and not view.audio and view.video == video
    assert mic.messages[-1] == ("spectrum", 0)
    d.playback.stop()
    d.playback.release.stop()
    d.playback.resume()
    assert view.audio and view.audio != audio
    now += 50
    feed(now)
    assert not view.sound
    click_control(d, "workspaceMonitors")
    assert not view.visible and not view.frame and not view.sound
    assert cam.messages[-1] == ("workspace", 0)
    assert d.images.workspace is None
    click_control(d, "workspaceCamera")
    assert view.video and view.video != video
    now += 100
    feed(now)
    assert not view.frame and not view.sound
    d.window.hide()
    QTest.qWait(25)
    assert not view.visible and not view.video and not view.audio
    assert d.devices.camera and d.devices.mic
