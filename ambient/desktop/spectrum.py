"""A display-only spectrum of one microphone block. No recording or detection."""

import numpy as np


class Spectrum:
    """Summarize speech and whistle frequencies without sharing raw audio."""

    def __init__(self, rate, block, serial):
        self.serial = serial
        self.window = np.hanning(block).astype("f")
        self.window *= 2 / max(1, self.window.sum())
        self.step = rate / block
        # Keep adjacent low notes distinct at the 32 ms block resolution.
        # Gradually widen the bands through the whistle range (up to 5 kHz).
        end = min(block // 2, round(5600 / self.step))
        self.edges = np.unique(np.round(np.geomspace(2, end, 49)).astype(int))
        self.start = self.edges[0]
        self.end = self.edges[-1]

    def measure(self, samples):
        data = samples.reshape(-1)
        if not np.isfinite(data).all():
            return [0.0] * (len(self.edges) - 1), 0
        amplitudes = np.abs(np.fft.rfft((data - data.mean()) * self.window))
        values = amplitudes[self.start : self.end]
        bands = np.maximum.reduceat(values, self.edges[:-1] - self.start)
        # Fixed dB scale keeps silence quiet and preserves changes in volume.
        levels = (20 * np.log10(np.maximum(bands, 1e-4)) + 66) / 60
        peak = int(np.argmax(values))
        power = values[peak] ** 2
        # Label only a distinct spectral line. Speech and ambient sounds can
        # have several peaks and should still light up the appropriate bars.
        tonal = power > 1e-5 and power > 0.35 * (values @ values)
        hz = 0
        if tonal:
            # Interpolate the Hann peak so a slow glide doesn't jump in
            # 31 Hz increments. Skip peaks cut off at the edge of the band.
            index = peak + self.start
            left, center, right = np.log(
                np.maximum(amplitudes[index - 1 : index + 2], 1e-8)
            )
            if center >= max(left, right) and (bend := 2 * center - left - right) > 0:
                offset = 0.5 * (right - left) / bend
                hz = round((index + offset) * self.step)
        return levels.clip(0, 1).tolist(), hz
