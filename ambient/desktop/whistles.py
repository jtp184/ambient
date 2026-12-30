"""Whistle practice and example tones. No gaze, speech model or desktop access."""

import io
import wave
from collections import deque
from math import ceil, floor, log2, sqrt
from statistics import median

import numpy as np

from ..audio import FRAME_MS, SIZE
from ..melody import check_patterns, intervals
from ..whistle import Whistles

TEST_MS = 60_000
TIPS = {
    "short": "Hold each note a little longer.",
    "long": "Try shorter notes with a small gap between them.",
    "unsteady": "Keep each note steady, then pause before changing pitch.",
    "ambiguous": "Make the step clearer. Try moving two or three semitones.",
    "few": "Try three separate notes. Leave a short gap after each.",
    "repeated": "Change pitch at least once.",
    "many": "Use up to seven notes. Pause at the end to finish.",
    "range": "Keep the whole tune inside your pitch range.",
    "reverse": "Glide in one direction or separate the notes.",
    "jump": "Bend the pitch smoothly or pause between notes.",
    "flat": "Bend the pitch a little more for a glide.",
    "interrupted": "Audio interrupted. Pause and start again.",
    "masked": "Another sound covered part of a note. Try a quieter spot.",
}


def bend_depth(low, high):
    return min(5.5, 0.85 * 12 * log2(high / low))


def example(pattern, options):
    """Make a quiet reference inside the chosen band, with no file on disk."""
    low, high = options.low_hz, options.high_hz
    key = sqrt(low * high)
    if pattern in ("arch", "dip"):
        depth = bend_depth(low, high)
        if depth < 4:
            raise ValueError("Widen your pitch range for a clear bend.")
        t = np.linspace(0, 2 * np.pi, 15 * SIZE)
        sign = -1 if pattern == "arch" else 1
        pitches = key * 2 ** (sign * depth * np.cos(t) / 24)
    elif pattern in ("rise", "fall"):
        depth = min(0.16 * key, 0.6 * min(key - low, high - key))
        if pattern == "fall":
            depth = -depth
        pitches = np.linspace(key - depth, key + depth, 14 * SIZE)
    else:
        check_patterns({"point": pattern})
        if not pattern:
            raise ValueError("Choose a melody first.")
        steps = [0]
        for step in pattern.split("-"):
            steps.append(steps[-1] + {"up": 1, "down": -1, "same": 0}[step])
        span = max(steps) - min(steps)
        interval = min(3, 0.9 * 12 * log2(high / low) / span)
        if interval < 1.4:
            raise ValueError("Widen your pitch range or use fewer consecutive steps.")
        middle = (max(steps) + min(steps)) / 2
        parts = []
        for step in steps:
            if parts:
                parts.append(np.zeros(4 * SIZE))
            hz = key * 2 ** ((step - middle) * interval / 12)
            parts.append(np.full((5 if options.quick_notes else 8) * SIZE, hz))
        pitches = np.concatenate(parts)
    # A short fade on both sides of each note avoids clicks.
    edges = np.flatnonzero(np.diff(np.r_[False, pitches > 0, False]))
    samples = np.zeros(len(pitches))
    for start, end in edges.reshape(-1, 2):
        phase = np.cumsum(pitches[start:end]) * (2 * np.pi / 16000)
        t = np.arange(len(phase))
        envelope = np.clip(np.minimum(t, len(t) - 1 - t) / 256, 0, 1)
        samples[start:end] = 0.055 * np.sin(phase) * envelope
    return samples.astype("f")


def example_wav(samples):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes((samples * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def held_pitch(trace, frame_ms):
    """A single steady tone for sizing the band, including out-of-band whistles."""
    end = len(trace)
    while end and not trace[end - 1]:
        end -= 1
    if end * frame_ms < 192:
        return None
    trim = end // 6
    center = trace[trim : end - trim]
    if not min(center) or 12 * log2(max(center) / min(center)) > 0.8:
        return None
    hz = round(median(center))
    return hz if 500 <= hz <= 5000 else None


def suggested_band(held):
    """Round outwards, leaving headroom for a slightly different performance."""
    if len(held) < 2 or max(held) - min(held) < 300:
        return []
    low, high = sorted(held)
    lower = max(500, 50 * floor((low - max(100, low * 0.08)) / 50))
    upper = min(5000, 50 * ceil((high + max(100, high * 0.08)) / 50))
    return [lower, upper] if upper - lower >= 500 else []


class Coach:
    """Keep just the latest trace and a few recognized patterns during a mic test."""

    serial = None

    def __init__(self, options, *, guided=False):
        # A melody-only calibration should never have a glide veto a note.
        # Glides still need a note reader to measure pauses and the trace.
        self.whistles = Whistles(
            options, practice=not guided or options.mode == "glides"
        )
        self.recent = deque(maxlen=5)
        self.held = deque(maxlen=2)
        self.last_tune = ""
        self.trace = deque(maxlen=640)
        self.levels = deque(maxlen=self.trace.maxlen)
        self.releases = deque(maxlen=self.trace.maxlen)
        self.pattern = ""
        self.pattern_count = 0
        self.last_update = -100
        self.hint = ""

    def clear_trace(self):
        self.trace.clear()
        self.levels.clear()
        self.releases.clear()

    def cancel(self, *, gap=False):
        self.whistles.reset()
        self.clear_trace()
        self.pattern = ""
        self.pattern_count = 0
        self.hint = TIPS["interrupted"] if gap else ""

    def push(self, ms, frame):
        melody = self.whistles.melody
        previous = melody.finished
        pattern = self.whistles.push(frame)
        if previous and not melody.finished:
            self.clear_trace()
            self.pattern = ""
            self.pattern_count = 0
            self.hint = ""
        # One level per pitch observation (16 or 32 ms), no audio retained.
        readings = self.whistles.readings
        blocks = np.asarray(frame).reshape(len(readings), -1)
        power = np.mean(blocks**2, axis=1)
        levels = np.clip((10 * np.log10(np.maximum(power, 1e-6)) + 60) / 44, 0, 1)
        self.block_levels = [round(float(v), 3) for v in levels]
        if not previous or not melody.finished:
            for (hz, quiet), level in zip(readings, self.block_levels, strict=True):
                if hz or self.trace:
                    self.trace.append(round(hz or 0))
                    self.levels.append(level)
                    self.releases.append(quiet)
        if pattern:
            self.pattern = pattern
            self.pattern_count += 1
            self.recent.appendleft(pattern)
            if pattern not in ("rise", "fall", "arch", "dip"):
                self.last_tune = pattern
        if not previous and melody.finished:
            if (
                not self.pattern
                and sum(bool(f) for f in self.trace) * melody.frame_ms >= 64
            ):
                self.recent.appendleft("")
            if hz := held_pitch(list(self.trace), melody.frame_ms):
                self.held.append(hz)
        if not pattern and previous == melody.finished and ms - self.last_update < 80:
            return None
        self.last_update = ms
        return ("whistle_test", self.summary())

    def summary(self):
        melody = self.whistles.melody
        glide = self.whistles.glides
        trace = list(self.trace)
        end = len(trace)
        while end and not trace[end - 1]:
            end -= 1
        tone = [f for f in trace if f]
        hz = tone[-1] if tone else 0
        reason = melody.reason
        if (
            not self.pattern
            and len(melody.notes) < 2
            and glide.reason in ("reverse", "jump", "flat")
        ):
            reason = glide.reason
        tip = self.hint
        if self.pattern:
            tip = (
                "Pause before the next whistle."
                if not melody.finished
                else "Ready for another whistle."
            )
        elif hz and hz < glide.low:
            tip = "Try a higher pitch or lower the minimum below."
        elif hz > glide.high:
            tip = "Try a lower pitch or raise the maximum below."
        elif self.whistles.bends and reason in ("reverse", "jump", "unsteady"):
            tip = "Sweep up and back or down and back in one breath. Finish near your starting pitch."
        elif reason and reason != "glide":
            tip = TIPS[reason]
        elif melody.quiet:
            tip = "Add the next note or pause to finish."
        elif tone:
            tip = "Keep going…"
        return {
            "trace": trace,
            "levels": list(self.levels),
            "releases": list(self.releases),
            "hz": hz,
            "low": min(tone, default=0),
            "high": max(tone, default=0),
            "duration": end * melody.frame_ms,
            "notes": [round(f) for f in melody.notes],
            "steps": intervals(melody.notes) or "",
            "pattern": self.pattern,
            "tip": tip,
            "lastTune": self.last_tune,
            "recent": list(self.recent),
            "held": list(self.held),
            "suggested": suggested_band(self.held),
            "finished": melody.finished,
        }


def demonstrate(pattern, options):
    """Use the same recognizer and plotting data as live practice."""
    samples = example(pattern, options)
    coach = Coach(options)
    frames = np.pad(samples, (0, SIZE * 30)).reshape(-1, SIZE)
    for i, frame in enumerate(frames):
        coach.push(i * FRAME_MS, frame)
    return coach.summary()
