"""Drive the production audio path with generated input. Never open a device."""

import sys

import numpy as np
import pytest

from ambient.audio import FRAME_MS, SIZE, Endpoint
from ambient.desktop import workers
from ambient.desktop.speech import AudioFrames, SpeechInput
from ambient.settings import Settings
from bench.melodies import phrase

ACTIVE = Settings.read(
    {
        "desktop": {"whistle": True},
        "whistle": {
            "mode": "both",
            "patterns": {"point": "up-down", "cancel": "down-up"},
        },
    }
)


class Score:
    def __init__(self):
        self.frames = []

    def reset(self):
        pass

    def __call__(self, frame):
        self.frames.append(frame)
        return float(frame[0] == 1)


def glide(speed, count=12):
    t = np.arange(SIZE * count) / 16000
    return (0.1 * np.sin(2 * np.pi * (2100 * t + speed / 2 * t**2))).reshape(-1, SIZE)


def run(audio, frames, start=0):
    return [
        event
        for i, frame in enumerate(frames, 1)
        if (event := audio.push(start + i * FRAME_MS, frame))
    ]


@pytest.mark.parametrize("rate", [16000, 44100, 48000, 96000])
def test_block_timestamps_account_for_conversion_buffer_and_queued_input(rate):
    adapter = AudioFrames(rate)
    block = round(rate * 0.032)
    for _ in range(2):
        stamps = []
        for i in range(1, 100):
            queued = (i % 4) * block
            stamp = 1000 + round(1000 * (i * block + queued) / rate)
            stamps.extend(ms for ms, _ in adapter.timed(np.zeros(block), stamp, queued))
        assert len(stamps) >= 96
        for i, stamp in enumerate(stamps, 1):
            assert abs(stamp - (1000 + i * FRAME_MS)) <= 1
        adapter.reset()


def test_whistle_tail_is_neither_a_second_trigger_nor_speech_history():
    vad = Score()
    decoded = []

    def decode(samples):
        decoded.append(samples)
        return " point here "

    audio = SpeechInput(Endpoint(vad, quiet=2), decode, ACTIVE)
    assert run(audio, glide(500, 8)) == [("whistle", 256, "rise", None)]
    audio.arm(10, 2256)
    assert not run(audio, glide(500, 30), 256)
    assert not vad.frames
    assert run(audio, [np.ones(SIZE), np.zeros(SIZE), np.zeros(SIZE)], 1216) == [
        ("onset", 1248, 10),
        ("final", 1312, 10, "point here"),
    ]
    assert len(decoded) == 1 and len(decoded[0]) == 3 * SIZE
    assert audio.serial is None


def test_arm_deadline_survives_an_unreleased_whistle():
    audio = SpeechInput(Endpoint(Score()), pytest.fail, ACTIVE)
    run(audio, glide(500, 8))
    audio.arm(1, 300)
    assert run(audio, glide(500), 256) == [("timeout", 320, 1)]


@pytest.mark.parametrize("source", ["rise", "fall"])
def test_profile_can_swap_cancellation_direction(source):
    settings = Settings.read(
        {
            "desktop": {"whistle": True},
            "controls": {
                "rising": "cancel" if source == "rise" else "ignore",
                "falling": "cancel" if source == "fall" else "ignore",
            },
        }
    )
    audio = SpeechInput(Endpoint(Score()), pytest.fail, settings)
    audio.arm(2, 2000)
    assert run(audio, glide(500 if source == "rise" else -500)) == [
        ("whistle", 256, source, 2)
    ]
    assert audio.serial is None
    assert not run(audio, glide(500 if source == "rise" else -500))
    assert not run(audio, np.zeros((4, SIZE)))
    assert not run(audio, glide(-500 if source == "rise" else 500))


def test_interruption_and_cancel_discard_partial_gestures():
    audio = SpeechInput(Endpoint(Score()), pytest.fail, ACTIVE)
    assert not run(audio, glide(500, 7))
    audio.cancel()
    assert not run(audio, glide(500, 20))
    audio.cancel(gap=True)
    assert not run(audio, glide(-500, 20))
    assert not run(audio, np.zeros((16, SIZE)))
    assert run(audio, glide(500)) == [("whistle", 256, "rise", None)]
    for setting in (
        Settings(),
        Settings.read(
            {"desktop": {"whistle": True}, "controls": {"triggers": ["hotkey"]}}
        ),
    ):
        silent = SpeechInput(Endpoint(Score()), pytest.fail, setting)
        assert silent.whistles is None
        assert not run(silent, glide(500))


def test_melody_cancels_current_request_but_never_replaces_it():
    audio = SpeechInput(Endpoint(Score()), pytest.fail, ACTIVE)
    rng = np.random.default_rng(10)
    frames = AudioFrames(16000)
    audio.arm(345, 10000)
    assert not run(audio, frames.push(phrase([1400, 1700, 1400], rng)))
    assert audio.serial == 345
    (cancel,) = run(audio, frames.push(phrase([1700, 1400, 1700], rng)), 3000)
    assert cancel[0] == "whistle" and cancel[2:] == ("down-up", 345)
    assert audio.serial is None


class Microphone:
    """Deterministic blocking input and worker pipe for one event loop."""

    def __init__(self, data, rate):
        self.rate = rate
        self.data = list(
            data[: len(data) // round(rate * 0.032) * round(rate * 0.032)].reshape(
                -1, round(rate * 0.032)
            )
        )
        self.events = []
        self.closed = False

    def InputStream(self, **options):
        assert options["channels"] == 1 and options["blocksize"] == round(
            self.rate * 0.032
        )
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    def query_devices(self, *args):
        return {"default_samplerate": self.rate, "name": "generated input"}

    def read(self, size):
        data = self.data.pop(0)
        assert size == len(data)
        return data[:, None], False

    read_available = 0
    PortAudioError = RuntimeError

    def send(self, message):
        self.events.append(message)

    def poll(self):
        return not self.data

    def recv(self):
        return "stop"


@pytest.mark.parametrize("rate", [16000, 44100, 48000])
def test_whistle_worker_does_not_open_models_or_expose_samples(monkeypatch, rate):
    samples = phrase([1400, 1700, 1450], np.random.default_rng(21), rate=rate)
    mic = Microphone(samples, rate)
    monkeypatch.setitem(sys.modules, "sounddevice", mic)
    monkeypatch.setattr(
        workers, "require_models", lambda *_: pytest.fail("voice models")
    )
    workers.mic(mic, None, ACTIVE, "whistle")
    assert mic.closed
    assert mic.events[0] == ("microphone", "generated input")
    assert {e[0] for e in mic.events} == {"microphone", "level", "whistle"}
    (event,) = [e for e in mic.events if e[0] == "whistle"]
    assert event[2:] == ("up-down", None)
    with pytest.raises(ValueError, match="Enable whistles"):
        workers.mic(mic, None, Settings(), "whistle")
    with pytest.raises(ValueError, match="Turn on voice"):
        SpeechInput(None, None, ACTIVE).arm(3, 9000)
