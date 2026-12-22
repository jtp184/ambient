import numpy as np
import pytest

from ambient.core import Event, Router
from ambient.whistle import Contours


def tone(slope):
    t = np.arange(512 * 12) / 16000
    return (0.1 * np.sin(2 * np.pi * (2100 * t + slope * t**2 / 2))).reshape(-1, 512)


@pytest.mark.parametrize("slope,expected", [(500, "rise"), (-500, "fall"), (0, None)])
def test_contour(slope, expected):
    detector = Contours()
    hits = [detector.push(frame) for frame in tone(slope)]
    assert hits == [None] * 7 + [expected] + [None] * 4


def test_abrupt_jump_and_release():
    d = Contours()
    jump = tone(0)
    jump[4:] = np.sin(2 * np.pi * 2800 * np.arange(512) / 16000)
    assert all(d.push(f) is None for f in jump)
    d.push(np.zeros(512))
    assert all(d.push(f) is None for f in tone(500))
    for _ in range(2):
        d.push(np.zeros(512))
    assert any(d.push(f) == "fall" for f in tone(-500))


def test_falling_cancels():
    r = Router({"left": -20, "right": 20})
    r.feed(Event(1, "contour", "rise"))
    assert r.armed_until > 1
    r.feed(Event(2, "contour", "fall"))
    assert r.armed_until < 2


def sweep(start, slope, *, delay=0.0, seconds=1.0):
    t = np.arange(round(seconds / 0.032) * 512) / 16000
    phase = start * t + slope * np.maximum(t - delay, 0) ** 2 / 2
    return (0.1 * np.sin(2 * np.pi * phase)).reshape(-1, 512)


@pytest.mark.parametrize("speed,delay", [(250, 0), (500, 0.22), (2200, 0)])
@pytest.mark.parametrize("direction,expected", [(-1, "fall"), (1, "rise")])
def test_variable_speed_and_level_lead_in(speed, delay, direction, expected):
    d = Contours()
    events = [
        i
        for i, frame in enumerate(sweep(2200, direction * speed, delay=delay), 1)
        if d.push(frame) == expected
    ]
    assert len(events) == 1
    assert d.MIN_FRAMES <= events[0] <= d.MAX_FRAMES
    assert events[0] > 8 if delay or speed == 250 else events[0] == 8


def test_pitch_interpolation_and_selectable_bass_range():
    from ambient.whistle import pitch

    frames = sweep(616, 500)
    assert pitch(frames[0]) == pytest.approx(624, abs=1)
    d = Contours()
    assert not any(d.push(frame) for frame in frames)
    bass = Contours(low=500)
    assert any(bass.push(frame) == "rise" for frame in frames)
    with pytest.raises(ValueError):
        Contours(low=1200, high=1150)


def test_reject_stairs_and_competing_partial():
    d = Contours()
    stairs = np.concatenate(
        [sweep(f, 0, seconds=0.096) for f in (2050, 2105, 2160, 2215)]
    )
    assert not any(d.push(frame) for frame in stairs)
    d.reset()
    assert not any(d.push(frame) for frame in sweep(2200, 500) + sweep(1100, 250))
    assert not d.peaks


def test_reset_discards_partial_and_bad_samples_keep_no_history():
    d = Contours()
    frames = tone(500)
    for frame in frames[:7]:
        assert d.push(frame) is None
    bad = frames[7].copy()
    bad[12] = float("nan")
    with pytest.raises(ValueError):
        d.push(bad)
    assert not d.peaks and not d.locked
    assert not any(d.push(frame) for frame in frames[8:])
    with pytest.raises(ValueError):
        d.push(frames[0][:-1])


def test_bounded_and_waits_for_release_even_after_a_long_note():
    d = Contours()
    for frame in sweep(2100, 0, seconds=10):
        assert d.push(frame) is None
    assert d.reason == "flat" and len(d.peaks) == d.MAX_FRAMES
    assert not any(d.push(frame) for frame in tone(500))
    d.push(np.zeros(512))
    d.push(np.zeros(512))
    assert list(filter(None, (d.push(f) for f in tone(-500)))) == ["fall"]


def test_single_detuned_frame_does_not_reverse_a_smooth_glide():
    d = Contours()
    peaks = [
        3195,
        3187,
        3154,
        3182,
        3177,
        3166,
        3158,
        3139,
        3134,
        3128,
        3123,
        3109,
        3111,
        3092,
    ]
    assert list(filter(None, (d.observe(hz) for hz in peaks))) == ["fall"]
    d.reset()
    peaks = [2200, 2220, 2240, 2240, 2220, 2200, 2180, 2160, 2140, 2120, 2100]
    assert not any(d.observe(hz) for hz in peaks)
    assert d.reason == "reverse"


def test_brief_masking_after_a_command_needs_a_full_release():
    d = Contours()
    assert any(d.push(frame) for frame in tone(500))
    for _ in range(3):
        d.push(np.zeros(512))
    assert not any(d.push(frame) for frame in tone(-500))
    for _ in range(4):
        d.push(np.zeros(512))
    assert any(d.push(frame) for frame in tone(-500))
