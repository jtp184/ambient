"""The whistle vocabulary is opt-in, relative and matched only after release."""

from dataclasses import replace

import numpy as np
import pytest

from ambient.config import Config, change
from ambient.core import Event
from ambient.melody import COMMANDS, STARTERS, Melody, intervals
from ambient.settings import Settings, Whistle, reference
from ambient.whistle import Whistles
from bench.melodies import every_shape, phrase, score
from bench.whistle_trials import detect


def notes(*values, duration=7, silence=4):
    for value in values:
        yield from [value] * duration
        yield from [None] * silence


def events(detector, data):
    return [event for sample in data if (event := detector.observe(sample))]


def test_prefix_is_not_a_command_and_the_pause_is_a_real_boundary():
    d = Melody()
    assert not events(d, notes(1100, 1300, 1100))
    assert not events(d, [None] * 7)
    assert not events(d, notes(1100))
    assert not events(d, [None] * 7)
    assert d.observe(None) == "up-down-same"
    assert not events(d, [None] * 500)
    assert events(d, notes(1800, 2200, 1800, silence=4)) == []
    assert events(d, [None] * 12) == ["up-down"]


def test_longest_pattern_round_trip_and_repeat_transposition():
    assert intervals([1500, 1510, 1750, 1460]) == "same-up-down"
    assert intervals([700, 720, 1020]) is None
    assert intervals([1500, 3200]) is None
    patterns = set(every_shape())
    assert len(patterns) == 1084
    for pattern in patterns:
        pitches = 2000 * 2 ** (score(pattern) / 12)
        assert intervals(pitches) == pattern
    assert "same-same" not in patterns


@pytest.mark.parametrize(
    "invalid,reason",
    [
        (notes(1400, duration=2), "short"),
        (notes(1400, duration=60), "long"),
        (notes(1900, 2000), "ambiguous"),
        (notes(1800, 1400, 1800, 1400, 1800), "many"),
        ([1120, 1200, 1350, 1450, None, None], "unsteady"),
    ],
)
def test_reject_whole_phrase_without_salvaging_a_suffix(invalid, reason):
    d = Melody()
    assert not events(d, [*invalid, *notes(1200, 1500, 1200), *[None] * 16])
    assert d.reason == reason and d.finished
    assert events(d, [*notes(1200, 1500, 1200), *[None] * 16]) == ["up-down"]


def test_forbid_repeated_alert_or_arbitrary_pitch():
    d = Melody()
    assert not events(d, [*notes(1400, 1400, 1400), *[None] * 12])
    assert d.reason == "repeated"
    assert not events(d, [*notes(2000, 2000), *[None] * 12])
    assert d.reason == "few"


def test_single_dropout_and_loss_reset():
    d = Melody()
    assert events(
        d,
        [1250] * 3
        + [None]
        + [1250] * 3
        + [None] * 3
        + list(notes(1500, 1250))
        + [None] * 12,
    ) == ["up-down"]
    d = Whistles(Whistle(mode="both"))
    assert not events(d.melody, notes(1200, 1500))
    with pytest.raises(ValueError):
        d.push(np.full(512, np.inf))
    assert not d.melody.notes and not d.glides.peaks


@pytest.mark.parametrize("quick", [True, False])
@pytest.mark.parametrize("key", [680, 1800, 3500])
def test_starter_tunes_from_audio_at_different_keys(quick, key):
    rng = np.random.default_rng(184)
    options = Whistle(mode="both", low_hz=500, high_hz=5000, quick_notes=quick)
    for tune in STARTERS.values():
        pitches = key * 2 ** (score(tune, [2] * 6) / 12)
        samples = phrase(pitches, rng, length=(0.08, 0.1) if quick else (0.2, 0.35))
        assert [e for e, _ in detect(samples, lambda: Whistles(options))] == [tune]
        assert not detect(samples, lambda: Whistles(Whistle()))


def test_quick_notes_are_opt_in_and_a_cutoff_does_not_finish_a_tune():
    rng = np.random.default_rng(221)
    clear = Whistle(mode="both")
    short = phrase([1700, 1300, 1700], rng, length=(0.072, 0.08))
    assert not detect(short, lambda: Whistles(clear))
    assert [
        e for e, _ in detect(short, lambda: Whistles(replace(clear, quick_notes=True)))
    ] == ["down-up"]
    for sequence in ([1700, 1400, 1700, 750], [750, 1700, 1400, 1700]):
        assert not detect(phrase(sequence, rng), lambda: Whistles(clear))


def test_custom_notes_and_profile_preferences_round_trip():
    cfg = Config("""
[whistle]
mode = "both"
low_hz = 500
pause_ms = 590
quick_notes = true
[whistle.patterns]
point = "down-up"
lens = "up-down"
[profiles.desk.whistle]
mode = "melodies"
[profiles.desk.whistle.patterns]
point = ""
focus = "down-up"
""")
    base = cfg.select()[0].settings
    assert base.whistle.meaning("down-up", base.controls) == "point"
    assert base.whistle.meaning("rise", base.controls) == "arm"
    desk = cfg.select("desk")[0]
    w = desk.settings.whistle
    assert w.pause_ms == 590 and w.low_hz == 500 and w.quick_notes
    assert w.meaning("down-up", desk.settings.controls) == "focus"
    assert w.meaning("up-down", desk.settings.controls) == "lens"
    assert w.meaning("rise", desk.settings.controls) == "ignore"
    desk.feed(Event(1, "contour", "rise"))
    assert desk.armed_until < 1
    assert Config(cfg.render("desk")).select()[0].settings == desk.settings
    assert Config("\n".join(reference())).select()[0].settings == Settings()
    assert not set(COMMANDS).intersection({"confirm", "type", "close", "control"})


@pytest.mark.parametrize(
    "setting",
    [
        'mode="listening"',
        "low_hz=480",
        "high_hz=5300",
        "pause_ms=120",
        "quick_notes=1",
        "low_hz=3600",
        'patterns="point"',
        "patterns.point=12",
        'patterns.point="up"',
        'patterns.point="same-same"',
        'patterns.point="down-same-up-up-up-up-up"',
        'patterns.point="up-left"',
        'patterns.confirm="down-up"',
        'patterns.close="up-down"',
    ],
)
def test_reject_invalid_settings_and_actions(setting):
    with pytest.raises(ValueError, match="whistle"):
        Config("[whistle]\n" + setting)


def test_new_assignment_cannot_reinterpret_an_existing_melody():
    text = change("", "base", ['whistle.patterns.point="down-up"'], [])
    with pytest.raises(ValueError, match="already assigned"):
        change(text, "base", ['whistle.patterns.lens="down-up"'], [])


def masked(samples, begin, end):
    """Mix a second, stationary tone for a known part of a gesture."""
    t = np.arange((end - begin) * 16) / 16000
    samples[16 * begin : 16 * end] += 0.055 * np.sin(2 * np.pi * 1125 * t)
    return samples


@pytest.mark.parametrize("quick", [True, False])
def test_a_brief_competitor_cannot_split_one_note_into_two(quick):
    from ambient.desktop.whistles import example

    opts = Whistle(mode="both", quick_notes=quick)
    d = Whistles(opts)
    tune = masked(example("up-down", opts), 64, 128)
    assert [p for p, _ in detect(tune, lambda: d, finish=True)] == ["up-down"]
    d.reset()
    tune = masked(example("up-down", opts), 64, 160)
    assert not detect(tune, lambda: d, finish=True)
    assert d.melody.reason == "masked"
    d.reset()
    glide = masked(masked(example("rise", opts), 112, 224), 288, 352)
    assert not detect(glide, lambda: d, finish=True)
    assert not d.reader.anchor


def test_faint_continuation_alone_cannot_build_a_valid_note():
    d = Melody(quick=True)
    for clear in (True, False, True, False):
        d.observe(1800, clear=clear)
    assert not events(d, [None] * 4 + list(notes(1400, 1800)) + [None] * 24)
    assert d.reason == "masked"


def test_six_note_set_separates_the_one_edit_variants_of_each_tune():
    from ambient.melody import SIX_NOTES, STEPS, caution

    def neighbors(tune):
        for i, _ in enumerate(tune):
            yield tune[:i] + tune[i + 1 :]
            for step in STEPS:
                yield (*tune[:i], step, *tune[i + 1 :])
                yield (*tune[:i], step, *tune[i:])
        for step in STEPS:
            yield (*tune, step)

    assert len(SIX_NOTES) == 8
    used = set()
    for command, pattern in SIX_NOTES.items():
        steps = pattern.split("-")
        assert len(steps) == 5 and not caution(pattern, command, SIX_NOTES)
        nearby = set(neighbors(tuple(steps)))
        assert used.isdisjoint(nearby)
        used.update(nearby)


def test_editor_warns_about_early_pauses_and_neighboring_tunes():
    from ambient.melody import caution

    assert "note 3" in caution("up-down-same-up", "focus", {"lens": "up-down"})
    assert "Precision lens" in caution("down-down", "point", {"lens": "up-down"})
    assert "starts with" in caution("down-up", "cancel", {"point": "down-up-up"})
    assert not caution("up-down-down", "point", {"point": "up-down"})


@pytest.mark.parametrize("quick", [False, True])
def test_six_note_examples_work_in_both_timing_modes(quick):
    from ambient.desktop.whistles import demonstrate
    from ambient.melody import SIX_NOTES

    opts = Whistle(mode="melodies", quick_notes=quick, patterns=SIX_NOTES)
    for command, pattern in SIX_NOTES.items():
        result = demonstrate(pattern, opts)
        assert result["pattern"] == pattern
        assert len(result["notes"]) == 6
        assert opts.meaning(pattern, Settings().controls) == command
