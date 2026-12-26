"""A bend is an entire out-and-back breath, followed by quiet."""

from dataclasses import replace

import numpy as np
import pytest

from ambient.audio import FRAME_MS, SIZE, Endpoint
from ambient.bends import Bends, bend
from ambient.desktop.speech import SpeechInput
from ambient.desktop.whistles import demonstrate, example
from ambient.settings import Settings, Whistle
from ambient.whistle import Whistles
from bench.bends import render
from bench.whistle_trials import detect

OPTIONS = Whistle(mode="bends")


def hear(samples, options=OPTIONS):
    return [name for name, _ in detect(samples, lambda: Whistles(options), finish=True)]


@pytest.mark.parametrize("quick", [False, True])
def test_bends_wait_for_release_and_do_not_share_their_breath_with_a_glide(quick):
    options = replace(OPTIONS, quick_notes=quick)
    for pattern in ("arch", "dip"):
        samples = example(pattern, options)
        coach = demonstrate(pattern, options)
        assert coach["pattern"] == pattern and coach["lastTune"] == ""
        assert coach["recent"] == [pattern]
        assert not hear(samples, Whistle(mode="melodies", quick_notes=quick))
        for offset in range(0, SIZE, 37):
            assert hear(np.pad(samples, (offset, 0)), options) == [pattern]
        detector = Whistles(options)
        assert not any(detector.push(frame) for frame in samples.reshape(-1, SIZE))
        assert not any(detector.push(np.zeros(SIZE)) for _ in range(3))
        assert detector.push(np.zeros(SIZE)) == pattern
        assert not any(detector.push(np.zeros(SIZE)) for _ in range(25))
        assert not hear(np.r_[samples, samples], options)
        assert not hear(np.r_[samples, np.zeros(SIZE), samples], options)
        assert (
            hear(np.r_[samples, np.zeros(SIZE * 14), samples], options) == [pattern] * 2
        )
    for melody in ("up-same-down", "up-down-up-down-up", "down-down"):
        assert hear(example(melody, options), options) == [melody]
        # A suffix cannot rescue an incomplete articulated tune.
        assert not hear(
            np.r_[example(melody, options), np.zeros(SIZE * 4), samples], options
        )


def test_only_one_smooth_turn_with_a_clear_return_fits():
    rng = np.random.default_rng(312)
    for options in (
        {"duration": 0.16},
        {"duration": 1.2},
        {"amplitude": 2},
        {"shape": "steps"},
        {"shape": "gap"},
        {"shape": "abandon"},
        {"shape": "one-way"},
        {"shape": "trill"},
    ):
        for _ in range(3):
            samples, _ = render(rng, "arch", **options)
            assert not ({"arch", "dip"} & set(hear(samples)))
    assert not bend([2000] * 22)
    assert not bend([1750] * 8 + [2200] * 8 + [1750] * 8)


def test_dropouts_boundaries_and_unclear_frames_cannot_enable_a_bend():
    notes = np.r_[np.linspace(1500, 2000, 14), np.linspace(2000, 1500, 14)]

    def read(pitches, clear=True):
        detector = Bends(1000, 4000)
        return [
            name
            for hz in [*pitches, *([None] * Bends.RELEASE)]
            if (name := detector.observe(hz, clear=clear))
        ]

    assert read(notes) == ["arch"]
    assert read([*notes[:5], None, *notes[6:]]) == ["arch"]
    assert not read([*notes[:5], None, None, *notes[6:]])
    assert not read([*notes[:5], None, *notes[6:8], None, *notes[9:]])
    assert not read([4500, *notes])
    assert not read(notes, clear=False)
    bends = Bends(1000, 4000)
    for _ in range(20000):
        bends.observe(1400)
    assert len(bends.peaks) <= 48
    assert not read([1400] * 50 + list(notes))
    signal = example("dip", OPTIONS).reshape(-1, SIZE)
    for gap in (False, True):
        detector = Whistles(OPTIONS)
        detector.push(signal[0])
        detector.interrupt(gap=gap)
        assert not any(detector.push(frame) for frame in signal[1:])
        assert not any(detector.push(np.zeros(SIZE)) for _ in range(16))


def test_bend_meanings_are_explicit_and_profile_limited():
    base = Settings()
    assert base.whistle.meaning("arch", base.controls) == "ignore"
    assert OPTIONS.meaning("rise", base.controls) == "ignore"
    assert OPTIONS.meaning("fall", base.controls) == "ignore"
    for key in ("arch", "dip"):
        for action in (
            "confirm",
            "point",
            "lens",
            "toggle",
            "mic_off",
            "arm",
            "cancel",
            "ignore",
        ):
            opts = Settings.read({"whistle": {"mode": "bends", key: action}})
            assert opts.whistle.meaning(key, opts.controls) == action
        for action in ("control", "type", "close", "anything"):
            with pytest.raises(ValueError):
                Settings.read({"whistle": {key: action}})
    with pytest.raises(ValueError, match="Widen"):
        example("dip", replace(OPTIONS, low_hz=3500))


def test_bend_cannot_arm_through_a_noisy_tail_or_complete_after_a_gap():
    class NoSpeech:
        def __call__(self, _):
            pytest.fail("started VAD before the current arm")

        def reset(self):
            pass

    settings = Settings.read(
        {"desktop": {"whistle": True}, "whistle": {"mode": "bends"}}
    )
    for noise in (0, 0.04):
        audio = SpeechInput(Endpoint(NoSpeech()), pytest.fail, settings)
        tail = np.random.default_rng(123).normal(0, noise, SIZE * 4)
        frames = np.r_[example("arch", OPTIONS), tail].reshape(-1, SIZE)
        results = [
            event
            for i, frame in enumerate(frames)
            if (event := audio.push(i * FRAME_MS, frame))
        ]
        assert results == [("whistle_retry" if noise else "whistle", 576, "arch", None)]
        assert audio.arm(8, 3500, True) == (noise == 0)
