"""Pitch contours from 32 ms, 16 kHz mono audio. No device access."""

from itertools import pairwise
from math import log

import numpy as np

from .audio import SIZE

WINDOW = np.hanning(SIZE)
HALF_WINDOW = np.hanning(SIZE // 2)
BIN_HZ = 16000 / SIZE


def pitch(frame, threshold=0.35):
    """Dominant narrow tone in Hz. Interpolate between the 31.25 Hz FFT bins."""
    if np.shape(frame) != (SIZE,) or not np.isfinite(frame).all():
        raise ValueError("Expected 512 finite samples")
    return _peak(frame, WINDOW, threshold)


def _peak(frame, window, threshold):
    power = abs(np.fft.rfft(frame * window)) ** 2
    peak = int(power.argmax())
    scale = SIZE // len(window)
    if not 12 // scale <= peak <= 176 // scale or power[peak] <= 1 / scale**2:
        return None
    band = power[peak - 1 : peak + 2]
    if band.sum() < threshold * power.sum():
        return None
    # A similarly strong second tone often signals a vowel, chord or alarm.
    # Keep two bins of guard space on either side of the Hann peak.
    if max(power[: peak - 2].max(), power[peak + 3 :].max()) > power[peak] / 8:
        return None
    # Parabolic interpolation in log power. A flat maximum is ambiguous.
    a, b, c = (log(max(float(x), 1e-30)) for x in band)
    curve = a - 2 * b + c
    if curve >= 0:
        return None
    return (peak + 0.5 * (a - c) / curve) * BIN_HZ * scale


class Contours:
    """Recognize one directional glide per breath, including a level lead-in."""

    MIN_FRAMES = 8
    MAX_FRAMES = 20

    def __init__(self, threshold=0.35, *, low=1000, high=4000):
        if not 0 < threshold <= 1:
            raise ValueError("Invalid tonal fraction")
        if not 500 <= low < high <= 5000:
            raise ValueError("Invalid whistle range")
        self.threshold = threshold
        self.low, self.high = low, high
        self.reset()

    def reset(self):
        self.peaks = []
        self.gaps = 0
        self.locked = False
        self.hz = None
        self.reason = ""

    def push(self, frame):
        try:
            hz = pitch(frame, self.threshold)
        except ValueError:
            self.reset()
            raise
        return self.observe(hz)

    def observe(self, hz):
        self.hz = hz
        if hz is None or not self.low <= hz <= self.high:
            self.gaps += 1
            # Brief masking in a sustained whistle can hide several peaks.
            # Require a longer release after issuing a command.
            release = 4 if self.reason in ("rise", "fall") else 2
            if self.gaps >= release or not self.locked:
                self.locked = False
                self.peaks.clear()
            return None
        self.gaps = 0
        if self.locked:
            return None
        self.peaks.append(hz)
        self.reason = ""
        if len(self.peaks) < self.MIN_FRAMES:
            return None

        steps = [b - a for a, b in pairwise(self.peaks)]
        delta = self.peaks[-1] - self.peaks[0]
        # Keep the raw jump veto. A single noisy peak inside a smooth
        # whistle should not by itself establish a reversal.
        smoothed = [self.peaks[0]]
        for i in range(1, len(self.peaks) - 1):
            smoothed.append(sorted(self.peaks[i - 1 : i + 2])[1])
        smoothed.append(self.peaks[-1])
        directed = [(b - a) if delta > 0 else (a - b) for a, b in pairwise(smoothed)]
        # Two steps separated by a plateau must not count as a glide.
        if max(map(abs, steps)) > 88:
            self.reason = "jump"
        elif sum(max(0, -s - 3) for s in directed) > 18:
            self.reason = "reverse"
        elif abs(delta) >= 3 * BIN_HZ and sum(s >= 5 for s in directed) >= 5:
            self.reason = "rise" if delta > 0 else "fall"
            self.locked = True
            return self.reason
        elif len(self.peaks) == self.MAX_FRAMES:
            self.reason = "flat"
        else:
            return None
        self.locked = True
        return None


class Whistles:
    """Recognize glides and articulated melodies in the same stream."""

    def __init__(self, options, *, practice=False):
        from .melody import Melody

        self.glides = Contours(low=options.low_hz, high=options.high_hz)
        self.use_glides = practice or options.mode != "melodies"
        self.quick = options.quick_notes
        self.pitches = ()
        self.melody = (
            Melody(options.pause_ms, quick=self.quick)
            if practice or options.mode != "glides"
            else None
        )

    def reset(self):
        self.glides.reset()
        if self.melody:
            self.melody.reset()

    def interrupt(self, *, gap=False):
        """Forget partial input at a session boundary, keeping the release latch."""
        glide = self.glides
        if gap or (glide.peaks and not glide.locked):
            glide.reset()
            glide.locked = True
            glide.reason = "interrupted"
        melody = self.melody
        if melody and (
            gap
            or (
                not melody.finished and (melody.frames or melody.notes or melody.reason)
            )
        ):
            melody.reset()
            melody.block("interrupted")

    def push(self, frame):
        try:
            glide = self.glides.push(frame)
        except ValueError:
            self.reset()
            raise
        if not self.use_glides:
            glide = None
        if not self.melody:
            return glide
        if self.quick:
            # Short attacks need twice the time resolution. Keep the original
            # 32 ms spectrum for the smoother glide estimate in both modes.
            self.pitches = (
                _peak(frame[: SIZE // 2], HALF_WINDOW, 0.45),
                _peak(frame[SIZE // 2 :], HALF_WINDOW, 0.45),
            )
        else:
            self.pitches = (self.glides.hz,)
        pattern = None
        for hz in self.pitches:
            pattern = self.note(hz) or pattern
        if glide:
            self.melody.block("glide")
        return glide or pattern

    def note(self, hz):
        if hz is not None and not self.glides.low <= hz <= self.glides.high:
            # A note crossing the configured boundary cannot stand in for
            # a pause between two valid notes, or complete a shorter tune.
            if self.melody.finished:
                self.melody.reset()
            self.melody.block("range")
            self.melody.quiet = 0
            return None
        return self.melody.observe(hz)
