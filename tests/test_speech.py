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
    assert {e[0] for e in mic.events} == {
        "microphone",
        "level",
        "whistle",
        "whistle_progress",
    }
    hints = [ev[2] for ev in mic.events if ev[0] == "whistle_progress"]
    assert hints[-1] is None
    assert {step for step, _ in hints[:-1]} == {"up", "up-down"}
    assert all(0 <= fraction < 1 for _, fraction in hints[:-1])
    (event,) = [e for e in mic.events if e[0] == "whistle"]
    assert event[2:] == ("up-down", None)
    with pytest.raises(ValueError, match="Enable whistles"):
        workers.mic(mic, None, Settings(), "whistle")
    with pytest.raises(ValueError, match="Turn on voice"):
        SpeechInput(None, None, ACTIVE).arm(3, 9000)


@pytest.mark.parametrize("quick", [True, False])
def test_practice_examples_use_the_actual_detector_and_never_save_audio(quick):
    import io
    import wave

    from ambient.desktop.whistles import demonstrate, example, example_wav
    from ambient.melody import STARTERS

    options = Settings.read({"whistle": {"quick_notes": quick}}).whistle
    for pattern in ("rise", "fall", *STARTERS.values(), "up-up-up-up-up-up"):
        result = demonstrate(pattern, options)
        assert result["pattern"] == pattern and result["finished"]
        assert result["recent"] == [pattern]
        assert options.low_hz < result["low"] < result["high"] < options.high_hz
        assert result["duration"] > 0
        if "-" in pattern:
            assert 0 in result["trace"] and result["lastTune"] == pattern
        samples = example(pattern, options)
        with wave.open(io.BytesIO(example_wav(samples))) as wav:
            assert wav.getnchannels() == 1 and wav.getframerate() == 16000
            assert wav.getnframes() == len(samples)
            assert np.abs(samples).max() < 0.06
    with pytest.raises(ValueError, match="Widen"):
        example(
            "up-up-up-up-up-up", Settings.read({"whistle": {"low_hz": 3500}}).whistle
        )
    with pytest.raises(ValueError):
        example("same-same", options)


def test_live_coach_only_publishes_bounded_numeric_traces_and_actionable_tips():
    from ambient.desktop.whistles import Coach, example

    coach = Coach(ACTIVE.whistle)
    run(coach, np.zeros((500, SIZE)))
    assert not coach.summary()["trace"]

    def practice(frames):
        results = run(coach, np.vstack((frames, np.zeros((32, SIZE)))))
        assert all(kind == "whistle_test" for kind, _ in results)
        return coach.summary()

    for _ in range(7):
        data = practice(example("up-down", ACTIVE.whistle).reshape(-1, SIZE))
    assert data["lastTune"] == "up-down" and len(data["recent"]) == 5
    assert data["duration"] == 1024
    assert "longer" in practice(glide(0, 2))["tip"]
    assert "Bend" in practice(glide(0, 30))["tip"]
    t = np.arange(SIZE * 12) / 16000
    assert (
        "higher"
        in practice((0.1 * np.sin(2 * np.pi * 600 * t)).reshape(-1, SIZE))["tip"]
    )
    assert (
        "lower"
        in practice((0.1 * np.sin(2 * np.pi * 4700 * t)).reshape(-1, SIZE))["tip"]
    )
    assert len(practice(glide(0, 1000))["trace"]) <= 640
    coach.cancel(gap=True)
    assert not coach.summary()["trace"] and "interrupted" in coach.summary()["tip"]


def test_practice_worker_has_an_independent_deadline_and_no_arm_path(monkeypatch):
    from ambient.desktop.whistles import example

    mic = Microphone(np.r_[example("up-down", ACTIVE.whistle), np.zeros(32000)], 16000)
    monkeypatch.setitem(sys.modules, "sounddevice", mic)
    monkeypatch.setattr(
        workers, "require_models", lambda *_: pytest.fail("voice models")
    )
    clock = [1000]

    def now():
        clock[0] += 16
        return clock[0]

    monkeypatch.setattr(workers, "now_ms", now)
    with pytest.raises(ValueError, match="timed out"):
        workers.mic(mic, None, ACTIVE, "practice", 900)
    commands = [(10, 2000)]
    mic.poll = lambda: bool(commands) or not mic.data
    mic.recv = lambda: commands.pop() if commands else "stop"
    workers.mic(mic, None, ACTIVE, "practice", 3000)
    assert mic.closed and mic.events[-1] == ("whistle_end",)
    assert {e[0] for e in mic.events} == {
        "microphone",
        "level",
        "whistle_test",
        "whistle_end",
    }
    assert any(
        e[1]["pattern"] == "up-down" for e in mic.events if e[0] == "whistle_test"
    )


@pytest.mark.parametrize("quick", [False, True])
def test_steady_notes_can_fit_a_personal_band_without_rearming(quick):
    from ambient.desktop.whistles import Coach, example
    from ambient.settings import Whistle

    options = Whistle(quick_notes=quick)
    coach = Coach(options)

    def note(frequency):
        t = np.arange(SIZE * 16) / 16000
        samples = 0.1 * np.sin(2 * np.pi * frequency * t)
        run(coach, np.vstack((samples.reshape(-1, SIZE), np.zeros((32, SIZE)))))
        return coach.summary()

    assert not note(645)["suggested"]
    summary = note(3290)
    assert summary["held"] == pytest.approx([645, 3290], abs=2)
    assert summary["suggested"] == [500, 3600]
    assert options.low_hz == 1000 and options.high_hz == 4000
    assert summary["recent"] == ["", ""]
    for pat in ("up-down", "down-up", "up-down"):
        run(
            coach,
            np.vstack((example(pat, options).reshape(-1, SIZE), np.zeros((30, SIZE)))),
        )
    assert coach.summary()["held"] == summary["held"]
    assert coach.summary()["recent"] == ["up-down", "down-up", "up-down", "", ""]
    note(800)
    assert not note(920)["suggested"]


def test_suggestions_do_not_depend_on_unstable_or_sub_band_tones():
    from ambient.desktop.whistles import held_pitch, suggested_band

    assert held_pitch([1500, 1500], 32) is None
    assert held_pitch([1500] * 5 + [0] * 3 + [1500] * 5, 32) is None
    assert held_pitch([1600, 1850] * 10, 32) is None
    assert held_pitch([420] * 15, 32) is None
    assert held_pitch([5100] * 15, 32) is None
    assert suggested_band([510, 4960]) == [500, 5000]
    assert suggested_band([550, 850]) == []


@pytest.mark.parametrize("quick", [False, True])
@pytest.mark.parametrize("length", [256, 385, 800])
def test_an_arming_melody_needs_a_quiet_release_through_the_worker_handoff(
    quick, length
):
    from ambient.desktop.whistles import example

    settings = Settings.read(
        {
            "desktop": {"whistle": True},
            "whistle": {
                "mode": "both",
                "patterns": {"arm": "up-down"},
                "quick_notes": quick,
                "pause_ms": length,
            },
        }
    )
    vad = Score()
    audio = SpeechInput(Endpoint(vad), pytest.fail, settings)
    tune = example("up-down", settings.whistle).reshape(-1, SIZE)
    silence = np.zeros(((length + 31) // 32, SIZE))
    noisy = silence.copy()
    noisy[3:6] = np.random.default_rng(0).normal(0, 0.03, (3, SIZE))
    assert not run(audio, tune)
    assert run(audio, noisy)[0][0] == "whistle_retry"
    assert not vad.frames and audio.serial is None
    for method in ("queued", "read", "cancel", "quiet"):
        assert not run(audio, tune)
        events = run(audio, silence)
        assert len(events) == 1 and events[0][0] == "whistle"
        if method == "queued":
            audio.discarded(noisy[3])
        elif method == "read":
            assert not run(audio, noisy[3:4], events[0][1])
        elif method == "cancel":
            audio.cancel()
        assert audio.arm(42, 5000, True) is (method == "quiet")
        assert not vad.frames
    assert run(audio, [np.ones(SIZE)]) == [("onset", 32, 42)]
    assert len(vad.frames) == 1


def test_worker_acknowledges_only_after_discarding_the_idle_queue(monkeypatch):
    vad = Score()
    audio = SpeechInput(Endpoint(vad), pytest.fail, ACTIVE)
    mic = Microphone(np.r_[np.ones(SIZE), np.zeros(SIZE)], 16000)
    monkeypatch.setitem(sys.modules, "sounddevice", mic)
    commands = [(8, workers.now_ms() + 2000)]
    mic.poll = lambda: bool(commands) or not mic.data
    mic.recv = lambda: commands.pop() if commands else "stop"
    mic.read_available = SIZE
    workers.stream_microphone(mic, "default", audio)
    assert ("armed", 8) in mic.events
    assert len(vad.frames) == 1 and not vad.frames[0].any()


@pytest.mark.parametrize("quick", [False, True])
def test_live_hints_are_read_only_and_never_resolve_ambiguous_prefixes(quick):
    from ambient.desktop.whistles import example
    from ambient.melody import guide

    patterns = {"point": "up-down", "focus": "up-down-up", "pause": "up-same"}
    assert not guide("", patterns)
    assert not guide("down", patterns)
    assert guide("up", patterns)["detail"] == "3 possible tunes"
    assert guide("up-down", patterns)["title"] == "Pause for Move pointer"
    assert guide("up-down", patterns)["detail"] == "Or keep going"
    assert guide("up-down-up", patterns)["complete"]
    assert guide("up-down", {"point": "up-down-up"})["detail"] == "Next · Up"
    assert not guide("up-down-up-same", patterns)
    for enabled in (False, True):
        options = Settings.read(
            {
                "desktop": {"whistle": True},
                "whistle": {
                    "mode": "melodies",
                    "patterns": patterns,
                    "guidance": enabled,
                    "quick_notes": quick,
                },
            }
        )
        audio = SpeechInput(None, None, options)
        steps = set()
        for i, block in enumerate(
            example("up-down-up", options.whistle).reshape(-1, SIZE)
        ):
            assert audio.push(i * FRAME_MS, block) is None
            if info := audio.progress():
                steps.add(info[0])
        assert steps == ({"up", "up-down"} if enabled else set())
        assert not run(audio, np.zeros((11, SIZE)), 2000)
        assert bool(audio.progress()) == enabled
        assert run(audio, np.zeros((1, SIZE)), 2352) == [
            ("whistle", 2384, "up-down-up", None)
        ]
        assert audio.progress() is None


def test_playback_drains_and_isolates_mic_then_requires_fresh_audio(monkeypatch):
    song = phrase([1400, 1700, 1450], np.random.default_rng(21))
    song = song[: len(song) // SIZE * SIZE]
    remaining = len(song) // SIZE + 20

    class Scheduled(Microphone):
        def poll(self):
            return len(self.data) in commands or not self.data

        def recv(self):
            return commands.pop(len(self.data), "stop")

    samples = np.concatenate((song, np.zeros(20 * SIZE), song))
    mic = Scheduled(samples, 16000)
    commands = {len(mic.data): "suspend", remaining + 2: (5, 2000), remaining: "resume"}
    monkeypatch.setitem(sys.modules, "sounddevice", mic)
    score = Score()
    audio = SpeechInput(Endpoint(score), pytest.fail, ACTIVE)
    workers.stream_microphone(mic, "default", audio)
    assert ("early", 5) in mic.events and not score.frames
    assert [e[2] for e in mic.events if e[0] == "whistle"] == ["up-down"]
    assert not commands


@pytest.mark.parametrize("rate", (16000, 44100, 48000))
def test_draft_transcribes_commands_as_words_and_closes_before_last_result(
    monkeypatch, rate
):
    from ambient.desktop import dictation

    block = round(rate * 0.032)
    samples = np.concatenate([np.ones(block * 8), np.zeros(block * 30)]).astype("f")
    mic = Microphone(samples, rate)

    class Energy(Score):
        def __call__(self, frame):
            return float(np.mean(frame) > 0.3)

    monkeypatch.setitem(sys.modules, "sounddevice", mic)
    monkeypatch.setattr(workers, "require_models", lambda *args: None)
    monkeypatch.setattr(dictation, "detector", lambda _: Energy())
    monkeypatch.setattr(
        dictation, "recognizer", lambda _: lambda audio: "close  confirm  type hello"
    )
    monkeypatch.setattr(dictation, "now_ms", lambda: 1000)
    workers.mic(mic, None, ACTIVE, "notes", 16000)
    assert mic.closed
    assert [e for e in mic.events if e[0] != "level"] == [
        ("microphone", "generated input"),
        ("notes_decoding",),
        ("note", "close confirm type hello", False),
        ("notes_done",),
    ]


def test_draft_timeout_finish_cancel_and_continuous_phrases(monkeypatch):
    from ambient.desktop import dictation

    class Scheduled(Microphone):
        def recv(self):
            return command

    monkeypatch.setattr(dictation, "detector", lambda _: Score())
    monkeypatch.setattr(dictation, "recognizer", lambda _: lambda audio: "words")
    monkeypatch.setattr(dictation, "now_ms", lambda: 1000)
    settings = Settings.read({"notes": {"continuous": True, "note_pause_ms": 256}})
    samples = np.repeat([1.0] * 5 + [0.0] * 10 + [1.0] * 5, SIZE)
    for command, count in (("finish", 2), ("stop", 1)):
        mic = Scheduled(samples, 16000)
        monkeypatch.setitem(sys.modules, "sounddevice", mic)
        dictation.dictate(mic, None, settings, 61000)
        assert mic.closed
        if command == "stop":
            assert ("notes_done",) not in mic.events
        received = sum(e[0] == "note" for e in mic.events)
        # Stop drops the partial phrase and any undelivered results.
        assert received == count if command == "finish" else received <= 1
    for expiry in [0, 1000, 61001]:
        with pytest.raises(ValueError, match="timed out"):
            dictation.dictate(mic, None, settings, expiry)


def test_draft_bounds_silence_impulses_and_long_speech():
    from ambient.desktop.dictation import Phrases

    notes = Phrases(Score(), ACTIVE.notes)
    silence = np.zeros(SIZE, dtype="f")
    voiced = np.ones(SIZE, dtype="f")
    for frame in [silence] * 100 + [voiced] * 3 + [silence] * 30:
        assert notes.push(frame) is None
    for frame in [voiced] * 312:
        if result := notes.push(frame):
            break
    assert result[1] and len(result[0]) == 312 * SIZE
    assert not notes.flush()
    with pytest.raises(ValueError, match="interrupted"):
        notes.push(np.full(SIZE, np.nan))


@pytest.mark.parametrize("command", ["preview", "stop", "mic_off"])
def test_a_downshift_tune_interrupts_an_armed_voice_command(command):
    options = Settings.read(
        {
            "desktop": {"whistle": True},
            "whistle": {"mode": "both", "patterns": {command: "up-down"}},
        }
    )
    audio = SpeechInput(Endpoint(Score()), pytest.fail, options)
    audio.arm(123, 10000)
    tune = phrase([1400, 1700, 1400], np.random.default_rng(7))
    (event,) = run(audio, AudioFrames(16000).push(tune))
    assert event[0] == "whistle" and event[2:] == ("up-down", 123)
    assert audio.serial is None
