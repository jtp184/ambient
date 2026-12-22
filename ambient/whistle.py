"""Pitch contours from 32 ms, 16 kHz mono audio. No device access."""

from itertools import pairwise
from math import log

import numpy as np

from .audio import SIZE

WINDOW = np.hanning(SIZE)
BIN_HZ = 16000 / SIZE


def pitch(frame, threshold=0.35):
    """Dominant narrow tone in Hz. Interpolate between the 31.25 Hz FFT bins."""
    if np.shape(frame) != (SIZE,) or not np.isfinite(frame).all():
        raise ValueError("Expected 512 finite samples")
    power = abs(np.fft.rfft(frame * WINDOW)) ** 2
    peak = int(power.argmax())
    if not 12 <= peak <= 176 or power[peak] <= 1:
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
    return (peak + 0.5 * (a - c) / curve) * BIN_HZ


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
            if self.gaps >= 2 or not self.locked:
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
        directed = steps if delta > 0 else [-s for s in steps]
        # Allow a little vibrato. Two large steps with a plateau between
        # them must not count as a continuous glide.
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
