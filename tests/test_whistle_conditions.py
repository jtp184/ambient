"""The noise challenge must separate wrong bindings from abstentions."""

import numpy as np
import pytest

from bench.whistle_conditions import mix, score


def test_whole_clip_rms_and_no_source_mutation():
    signal = np.ones(200, dtype="f") * 0.1
    noise = np.ones(800, dtype="f") * 0.05
    result = mix(signal, noise, 20, 100)
    assert result[150] == pytest.approx(0.11)
    assert result[350] == pytest.approx(0.01)
    np.testing.assert_equal(noise, np.full_like(noise, 0.05))
    with pytest.raises(ValueError):
        mix(signal, np.zeros_like(noise), 20, 100)


def test_early_late_different_and_extra_activations_are_not_successes():
    def assess(*events):
        return score(events, "up-down", ["up-down", "fall"], 1000, 1720)

    assert assess(("up-down", 1300)) == "hit"
    assert assess() == "miss"
    assert assess(("up-down", 900)) == "timing or extra"
    assert assess(("up-down", 1730)) == "timing or extra"
    assert assess(("up-down", 1300), ("up-down", 1600)) == "timing or extra"
    assert assess(("up-up", 1310)) == "unassigned"
    assert assess(("up-down", 1300), ("fall", 1920)) == "different binding"


@pytest.mark.parametrize("gesture", ["rise", "up-down"])
@pytest.mark.parametrize("rate", [16000, 44100, 48000])
def test_audio_handoff_discards_idle_blocks_and_reports_onset_from_signal(
    gesture, rate
):
    from ambient.audio import SIZE, Endpoint
    from ambient.desktop.speech import SpeechInput
    from ambient.desktop.whistles import example
    from bench.voice_handoff import SETTINGS, replay

    class Score:
        def reset(self):
            pass

        def __call__(self, frame):
            return float(np.mean(frame**2) > 0.02)

    def decode(samples):
        assert np.max(abs(samples[:SIZE])) < 0.001
        return "point here"

    audio = SpeechInput(Endpoint(Score()), decode, SETTINGS)
    tone = example(gesture, SETTINGS.whistle)
    speech = np.random.default_rng(42).normal(0, 0.22, SIZE * 10)
    kind, text, onset = replay(audio, tone, speech, rate, 640, 1)
    assert kind == "final" and text == "point here"
    assert 0 <= onset <= 64


def test_song_counts_distinct_clips_and_multiple_events_separately():
    from ambient.desktop.whistles import example
    from ambient.settings import Whistle
    from bench.song_whistles import FILES, PAIRS, summarize

    assert len(PAIRS) == 64 and len(FILES) == 128
    assert all(len(pair) == 2 for pair in PAIRS)
    options = Whistle(mode="both")
    signal = example("up-down", options)
    clip = np.r_[signal, np.zeros(16000), signal]
    seconds, counts = summarize([clip, np.zeros(16000)], {"both": options})
    assert seconds == pytest.approx(2 + len(signal) / 8000)
    assert counts["both"]["any pattern"] == counts["both"]["starter melodies"] == 1
    assert counts["both"]["glides"] == 0 and counts["both"]["up-down"] == 2


def test_held_song_files_are_distinct_and_count_the_longer_set():
    from ambient.desktop.whistles import example
    from ambient.melody import SIX_NOTES
    from ambient.settings import Whistle
    from bench.song_whistles import FILES, HELD, manifest, summarize

    held = manifest(HELD)
    assert len(held) == 56 and held.keys().isdisjoint(FILES)
    options = Whistle(mode="melodies", quick_notes=True)
    _, counts = summarize([example(SIX_NOTES["arm"], options)], {"quick": options})
    assert counts["quick"]["six-note set"] == 1
    assert counts["quick"]["starter melodies"] == 0
