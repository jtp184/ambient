"""Pitch contours from 32 ms, 16 kHz mono audio. No device access."""

import numpy as np

from .audio import SIZE

WINDOW = np.hanning(SIZE)


class Contours:
    def __init__(self, threshold=0.35):
        if not 0 < threshold <= 1:
            raise ValueError("Invalid tonal fraction")
        self.threshold = threshold
        self.reset()

    def reset(self):
        self.peaks = []
        self.gaps = 0

    def push(self, frame):
        if np.shape(frame) != (SIZE,) or not np.isfinite(frame).all():
            self.reset()
            raise ValueError("Expected 512 finite samples")
        power = abs(np.fft.rfft(frame * WINDOW)) ** 2
        peak = int(power.argmax())
        if not (
            32 <= peak <= 128
            and power[peak] > 1
            and power[peak - 1 : peak + 2].sum() >= self.threshold * power.sum()
        ):
            self.gaps += 1
            if self.gaps >= 2 or len(self.peaks) < 8:
                self.peaks.clear()
            return
        self.gaps = 0
        if len(self.peaks) == 8:
            return
        self.peaks.append(peak)
        if len(self.peaks) != 8:
            return
        steps = [b - a for a, b in zip(self.peaks, self.peaks[1:])]
        # Reject abrupt jumps and reversals even if the endpoints differ.
        if max(map(abs, steps)) > 2:
            return
        if min(steps) >= 0 and sum(steps) >= 3:
            return "rise"
        if max(steps) <= 0 and sum(steps) <= -3:
            return "fall"
