"""Feed real pitch detection and the guided mic session without opening a device."""

import sys

import numpy as np
import pytest

from ambient.audio import FRAME_MS, SIZE
from ambient.desktop import workers
from ambient.desktop.whistle_calibration import CalibrationCoach, closing_pause
from ambient.desktop.whistles import Coach, example
from ambient.settings import Settings, Whistle
from tests.test_speech import Microphone


def tone(hz, count=16):
    return (0.07 * np.sin(2 * np.pi * hz * np.arange(count * SIZE) / 16000)).astype("f")


def gap(n=30):
    return np.zeros(n * SIZE, dtype="f")


def triplets(gaps=(4, 4, 17, 5, 4, 30)):
    return np.concatenate([np.r_[tone(1700, 6), gap(rest)] for rest in gaps])


def play(coach, *samples):
    events = []
    for i, frame in enumerate(np.concatenate(samples).reshape(-1, SIZE)):
        if event := coach.push(100 + i * FRAME_MS, frame):
            assert event[0] == "whistle_test"
            events.append(event[1])
    return events[-1]


@pytest.mark.parametrize("quick", [False, True])
@pytest.mark.parametrize("mode", ["glides", "both", "melodies", "bends"])
def test_guided_whistles_adapt_then_require_complete_matching_patterns(mode, quick):
    options = Whistle(mode=mode, quick_notes=quick, pause_ms=256)
    coach = CalibrationCoach(options, {})
    low = play(coach, tone(900), gap())
    assert low["calibration"]["stage"] == "range"
    assert not coach.band
    play(coach, tone(1000), gap())
    assert not coach.band and "higher" in coach.feedback
    play(coach, tone(2600), gap())
    assert coach.stage == "timing" and coach.band == [800, 2850]
    play(coach, triplets((9, 4, 5, 3, 5, 30)))
    assert coach.stage == "timing" and "again" in coach.feedback
    play(coach, triplets((9, 4, 20, 4, 4, 30)))
    assert coach.stage == "patterns" and 288 < coach.pause < 640
    assert coach.whistles.melody.pause * coach.whistles.melody.frame_ms == coach.pause
    assert coach.whistles.glides.low == 800
    play(coach, example(coach.patterns[-1], coach.options), gap())
    assert not coach.matched
    for pattern in coach.patterns:
        play(coach, example(pattern, coach.options))
        assert pattern not in coach.matched
        result = play(coach, gap())
        assert coach.matched[-1] == pattern
    assert result["calibration"]["stage"] == "review"
    assert options.low_hz == 1000 and options.pause_ms == 256


def test_pauses_reject_ambiguous_or_impossible_spacing_and_reset_partial_attempts():
    assert closing_pause([96, 128, 800, 224, 128]) == 416
    assert closing_pause([64, 64, 320, 64, 64]) == 256
    assert not closing_pause([220, 96, 256, 100, 100])
    assert not closing_pause([820, 90, 1500, 120, 120])
    coach = CalibrationCoach(Whistle(), {"band": [900, 2400]})
    play(coach, tone(1300, 6), gap(4), tone(1300, 6), gap())
    assert coach.timing.count == 2
    coach.cancel(gap=True)
    assert not coach.timing.count and coach.stage == "timing"
    play(coach, tone(1300, 2), gap())
    assert not coach.timing.count and "longer" in coach.feedback
    play(coach, tone(4000, 6), gap())
    assert not coach.timing.count and "range" in coach.feedback


@pytest.mark.parametrize("quick", [False, True])
def test_pause_trial_measures_gaps_even_with_gliding_and_different_pitches(quick):
    options = Whistle(mode="melodies", quick_notes=quick)
    coach = CalibrationCoach(options, {"band": [900, 2800]})
    bends = []
    for hz, rest in zip((1350, 1420, 2230, 1010, 1750, 1370), (4, 4, 17, 5, 4, 30)):
        wave = np.sin(
            np.cumsum(np.linspace(hz, hz + 440, SIZE * 6)) * 2 * np.pi / 16000
        )
        bends.extend((0.06 * wave, gap(rest)))
    play(coach, *bends)
    assert coach.stage == "patterns"
    assert coach.pause == closing_pause([128, 128, 544, 160, 128])
    # Pattern matching still rejects the same drifting notes.
    play(coach, *bends)
    assert coach.stage == "patterns" and not coach.matched


@pytest.mark.parametrize("quick", [False, True])
def test_plot_levels_keep_time_with_pitch_and_show_sound_in_unpitched_gaps(quick):
    coach = Coach(Whistle(quick_notes=quick))
    noise = np.random.default_rng(6).normal(0, 0.008, 2 * SIZE)
    result = play(coach, tone(1200, 6), noise, gap(2), tone(1500, 6) / 3, gap())
    levels = result["levels"]
    assert len(levels) == len(result["trace"]) <= 640
    scale = 2 if quick else 1
    assert levels[0] > levels[11 * scale] > levels[6 * scale] > levels[8 * scale] == 0
    assert result["trace"][6 * scale] == 0
    assert all(0 <= level <= 1 for level in levels)
    coach.cancel()
    assert not coach.summary()["levels"]


def test_practice_worker_stops_at_review_without_starting_command_audio(monkeypatch):
    samples = np.r_[
        tone(900),
        gap(),
        tone(2600),
        gap(),
        triplets(),
        example("rise", Whistle()),
        gap(),
        example("fall", Whistle()),
        gap(),
    ]
    mic = Microphone(samples, 16000)
    monkeypatch.setitem(sys.modules, "sounddevice", mic)
    monkeypatch.setattr(workers, "require_models", lambda *_: pytest.fail("voice"))
    monkeypatch.setattr(workers, "now_ms", lambda: 1000)
    workers.mic(mic, None, Settings(), "practice", 60_000, {})
    assert mic.closed and mic.events[-1] == ("whistle_end",)
    assert mic.events[-2][1]["calibration"]["stage"] == "review"
    assert {event[0] for event in mic.events} <= {
        "microphone",
        "level",
        "whistle_end",
        "whistle_test",
    }


def test_quiet_guide_resumes_and_saves_only_after_review(workspace, monkeypatch):
    from PySide6.QtTest import QTest

    from tests.qt_helpers import StubWorker, click_control, item

    d = workspace
    d.window.resize(1000, 800)
    d.profile("quiet", False)
    options = d.prefs.router.settings.whistle
    checkpoints = []

    def start(target, root, settings, mode, deadline, checkpoint):
        assert target is workers.mic and mode == "practice" and deadline
        checkpoints.append(checkpoint)
        return StubWorker(("microphone", "Example mic"))

    monkeypatch.setattr(workers, "Worker", start)
    click_control(d, "navCalibration")
    click_control(d, "calibrateWhistles")
    click_control(d, "startWhistleGuide")
    d.pump()
    assert d.devices.testing and not d.session.enabled
    first = CalibrationCoach(options, checkpoints[-1])
    event = play(first, tone(900), gap(), tone(2600), gap())
    d.handle("whistle_test", (event,))
    assert "groups" in item(d.window, "whistleStep").property("text")
    d.whistles.applyCalibration()
    assert d.prefs.saved is None
    d.whistles.tick(d.whistles.deadline)
    QTest.qWait(40)
    assert not d.devices.testing
    assert item(d.window, "startWhistleGuide").property("text") == "Continue"
    click_control(d, "startWhistleGuide")
    d.pump()
    coach = CalibrationCoach(options, checkpoints[-1])
    assert coach.stage == "timing"
    event = play(coach, triplets())
    d.handle("whistle_test", (event,))
    for shape in coach.patterns:
        event = play(coach, example(shape, coach.options), gap())
        d.handle("whistle_test", (event,))
    QTest.qWait(40)
    assert not d.devices.testing and not d.devices.active
    assert d.prefs.saved is None and not d.session.enabled
    click_control(d, "saveWhistleGuide")
    proposed = d.prefs.router.settings
    assert not proposed.desktop.whistle and proposed.controls.triggers == ("hotkey",)
    assert proposed.whistle == coach.options
    assert d.prefs.config.select("base")[0].settings.whistle == options
    assert not d.whistles.trace


def test_guide_rejects_multiple_glides_in_one_attempt_and_checks_the_active_mode():
    options = Whistle()
    draft = {"band": [900, 2900], "pause": 384, "matched": []}
    coach = CalibrationCoach(options, draft)
    play(coach, example("fall", options), gap(5), example("rise", options), gap())
    assert coach.retry and not coach.matched and "One shape" in coach.feedback
    play(coach, example("rise", options), gap())
    assert not coach.retry and coach.matched == ["rise"]
    assert not draft["matched"]
    melodies = CalibrationCoach(Whistle(mode="melodies"), draft)
    assert not melodies.whistles.use_glides
    play(melodies, example("rise", options), gap())
    assert not melodies.matched


def test_bends_request_more_room_before_timing_and_timing_ignores_failed_tail():
    coach = CalibrationCoach(Whistle(mode="bends"), {})
    play(coach, tone(3900), gap(), tone(4300), gap())
    assert coach.retry and coach.stage == "range" and not coach.pitches
    play(coach, tone(1200), gap(), tone(2500), gap())
    assert coach.stage == "timing"
    play(coach, tone(1700, 2), gap(4), tone(1700, 6), gap(4), tone(1700, 6), gap())
    assert not coach.timing.count and coach.retry
    play(coach, triplets())
    assert coach.stage == "patterns" and not coach.retry


def test_can_test_one_shape_and_redo_pauses_without_losing_range(
    workspace, monkeypatch
):
    from tests.qt_helpers import click_control, fake_mic, item

    d = workspace
    fake_mic(d, monkeypatch)
    click_control(d, "navCalibration")
    click_control(d, "calibrateWhistles")
    coach = CalibrationCoach(Whistle(), {"band": [950, 3100], "pause": 448})
    d.whistles.update(
        play(
            coach,
            example("rise", coach.options),
            gap(),
            example("fall", coach.options),
            gap(),
        )
    )
    assert d.whistles.draft["stage"] == "review"
    click_control(d, "togglePatternTest")
    click_control(d, "whistleTest")
    d.pump()
    assert d.devices.testing and d.whistles.trace["pattern"] == "up-down"
    click_control(d, "whistleTest")
    click_control(d, "togglePatternTest")
    assert d.whistles.draft["stage"] == "review"
    click_control(d, "redoWhistlePauses")
    assert not d.devices.active
    assert d.whistles.draft["band"] == [950, 3100]
    assert not d.whistles.draft["pause"] and not d.whistles.draft["matched"]
    assert "groups of three" in item(d.window, "whistleStep").property("text")
    assert not d.prefs.saved
    d.profile("quiet", False)
    assert not d.whistles.draft


@pytest.mark.parametrize("quick", [False, True])
def test_weak_residual_and_reopening_threshold_match_live_and_calibration(quick):
    options = Whistle(mode="melodies", quick_notes=quick)
    # The residual is loud enough to pass the old absolute pitch threshold.
    # Once closed, a slightly louder tail must not reopen the note.
    samples = []
    for hz, rest in zip((1600, 1900, 1600) * 2, (4, 4, 17, 5, 4, 12), strict=True):
        samples.extend((tone(hz, 6) * 2, tone(hz, 1) * 0.22, tone(hz, rest - 1) * 0.36))
    coach = CalibrationCoach(options, {"band": [1000, 2500]})
    play(coach, *samples, gap())
    assert coach.stage == "patterns"
    assert coach.pause == closing_pause([128, 128, 544, 160, 128])
    test = Coach(options)
    result = play(test, *samples[:9], gap())
    assert result["pattern"] == "up-down"
    scale = 2 if quick else 1
    assert result["trace"][6 * scale : 10 * scale] == [0] * (4 * scale)
    assert all(result["releases"][6 * scale : 10 * scale])
    assert min(result["levels"][6 * scale : 10 * scale]) > 0
    # A real quiet gap lets a much softer whistle begin a new phrase.
    result = play(test, example("down-up", options) * 0.25, gap())
    assert result["pattern"] == "down-up"


@pytest.mark.parametrize("quick", [False, True])
def test_competing_tones_never_supply_a_release_or_finish_a_prefix(quick):
    options = Whistle(mode="melodies", quick_notes=quick)
    bridge = (tone(1310, 4) + tone(2210, 4)) * 0.5
    joined = np.concatenate([np.r_[tone(hz, 6), bridge] for hz in (1600, 1900, 1600)])
    result = play(Coach(options), joined, gap())
    assert not result["pattern"] and not result["notes"]
    assert not any(result["releases"][: 30 * (2 if quick else 1)])
    coach = CalibrationCoach(options, {"band": [1000, 2500]})
    play(coach, joined, gap(16), joined, gap())
    assert not coach.timing.count and not coach.pause
    assert coach.retry and "fade" in coach.feedback
    play(coach, triplets())
    assert coach.stage == "patterns"
    result = play(Coach(options), example("up-down", options), bridge, gap())
    assert not result["pattern"]


def test_guided_beat_sizes_show_the_peak_levels_that_passed_the_gate():
    coach = CalibrationCoach(Whistle(), {"band": [1000, 2500]})
    result = play(coach, tone(1600, 6), gap(4), tone(1900, 6) / 3, gap(4))
    draft = result["calibration"]
    assert draft["count"] == 2 and draft["currentLevel"] == 0
    assert draft["volumes"] == [max(result["levels"][:6]), max(result["levels"][10:16])]
    assert draft["volumes"][0] > draft["volumes"][1] > 0
