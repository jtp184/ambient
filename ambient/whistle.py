"""Pitch contours from 32 ms, 16 kHz mono audio. No device access."""

from itertools import pairwise
from math import log

import numpy as np

from .audio import FRAME_MS, SIZE
from .bends import Bends

WINDOW = np.hanning(SIZE)
HALF_WINDOW = np.hanning(SIZE // 2)
BIN_HZ = 16000 / SIZE
HALF_THRESHOLD = 0.45


def pitch(frame, threshold=0.35):
    """Dominant narrow tone in Hz. Interpolate between the 31.25 Hz FFT bins."""
    return _pitch(_spectrum(frame), threshold)


def _spectrum(frame):
    if np.shape(frame) != (SIZE,) or not np.isfinite(frame).all():
        raise ValueError("Expected 512 finite samples")
    return abs(np.fft.rfft(frame * WINDOW)) ** 2


def _dominant(power, scale, threshold):
    peak = int(power.argmax())
    if not 12 // scale <= peak <= 176 // scale or power[peak] <= 1 / scale**2:
        return None
    band = power[peak - 1 : peak + 2]
    if band.sum() < threshold * power.sum():
        return None
    # A similarly strong second tone often signals a vowel, chord or alarm.
    # Keep two bins of guard space on either side of the Hann peak.
    if max(power[: peak - 2].max(), power[peak + 3 :].max()) > power[peak] / 8:
        return None
    return peak


def _frequency(power, peak, scale):
    if peak is None:
        return None
    band = power[peak - 1 : peak + 2]
    # Parabolic interpolation in log power. A flat maximum is ambiguous.
    a, b, c = (log(max(float(x), 1e-30)) for x in band)
    curve = a - 2 * b + c
    if curve >= 0:
        return None
    return (peak + 0.5 * (a - c) / curve) * BIN_HZ * scale


def _pitch(power, threshold):
    return _frequency(power, _dominant(power, 1, threshold), 1)


def _weights(scale, low):
    # Reduce rumble by at most 15 dB when following an existing pitch.
    hz = np.fft.rfftfreq(SIZE // scale, 1 / 16000)
    return np.clip((hz / min(900, low)) ** 4, 10**-1.5, 1)


class NotePitch:
    """Distinguish an interrupted note from a break covered by another sound."""

    def __init__(self, quick, low):
        self.scale = 2 if quick else 1
        self.threshold = HALF_THRESHOLD if quick else 0.35
        self.weights = _weights(self.scale, low)
        self.reset()

    def reset(self):
        self.anchor = None
        self.masked_ms = 0

    def push(self, spectrum, peak):
        if peak is not None:
            self.anchor = peak, spectrum[peak]
            self.masked_ms = 0
        elif self.anchor:
            # Only follow a local maximum close to a previous clear pitch.
            # Bound the search to bins where interpolation is possible.
            center, level = self.anchor
            power = spectrum * self.weights
            peak = center - 2 + int(power[center - 2 : center + 3].argmax())
            if (
                not 12 // self.scale <= peak <= 176 // self.scale
                or spectrum[peak] < max(0.2 * level, 1 / self.scale**2)
                or power[peak - 1 : peak + 2].sum() < 0.07 * power.sum()
                or power[peak] < max(power[peak - 1], power[peak + 1])
            ):
                self.reset()
                return None
            if peak == _dominant(power, self.scale, self.threshold):
                self.anchor = peak, spectrum[peak]
                self.masked_ms = 0
            else:
                self.anchor = peak, level
                self.masked_ms += FRAME_MS // self.scale
        return _frequency(spectrum, peak, self.scale)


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
    """Use one continuous gesture family alongside articulated melodies."""

    def __init__(self, options, *, practice=False):
        from .melody import Melody

        self.glides = Contours(low=options.low_hz, high=options.high_hz)
        self.bends = (
            Bends(options.low_hz, options.high_hz) if options.mode == "bends" else None
        )
        if self.bends:
            self.bend_weights = _weights(2, options.low_hz)
        self.use_glides = not self.bends and (practice or options.mode != "melodies")
        self.quick = options.quick_notes
        self.pitches = ()
        self.melody = (
            Melody(options.pause_ms, quick=self.quick)
            if practice or options.mode != "glides"
            else None
        )
        self.reader = NotePitch(self.quick, options.low_hz) if self.melody else None

    def reset(self):
        self.glides.reset()
        if self.bends:
            self.bends.reset()
        self.pitches = ()
        if self.melody:
            self.reader.reset()
            self.melody.reset()

    def interrupt(self, *, gap=False):
        """Forget partial input at a session boundary, keeping the release latch."""
        glide = self.glides
        if gap or (glide.peaks and not glide.locked):
            glide.reset()
            glide.locked = True
            glide.reason = "interrupted"
        melody = self.melody
        if self.bends and (gap or self.bends.peaks):
            self.bends.reset(interrupted=True)
        if self.reader:
            self.reader.reset()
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
            power = _spectrum(frame)
        except ValueError:
            self.reset()
            raise
        peak = _dominant(power, 1, self.glides.threshold)
        glide = self.glides.observe(_frequency(power, peak, 1))
        if not self.use_glides:
            glide = None
        if not self.melody:
            return glide
        if self.quick or self.bends:
            # Short attacks need twice the time resolution. Keep the original
            # 32 ms spectrum for the smoother glide estimate in both modes.
            halves = (
                abs(np.fft.rfft(frame[: SIZE // 2] * HALF_WINDOW)) ** 2,
                abs(np.fft.rfft(frame[SIZE // 2 :] * HALF_WINDOW)) ** 2,
            )
            peaks = [_dominant(s, 2, HALF_THRESHOLD) for s in halves]
            if self.bends:
                # A bend cannot be a suffix of an unfinished melody. Inspect
                # both half frames before the note reader advances this block.
                for spectrum, half_peak in zip(halves, peaks, strict=True):
                    if (
                        half_peak is not None
                        and not self.bends.peaks
                        and not self.melody.finished
                        and (self.melody.notes or self.melody.reason)
                    ):
                        self.bends.blocked = True
                    clear = half_peak is not None
                    if not clear and self.bends.peaks and not self.bends.blocked:
                        half_peak = _dominant(
                            spectrum * self.bend_weights, 2, HALF_THRESHOLD
                        )
                    gesture = self.bends.observe(
                        _frequency(spectrum, half_peak, 2), clear=clear
                    )
                    if gesture:
                        glide = gesture
        spectra = zip(halves, peaks, strict=True) if self.quick else ((power, peak),)
        pattern = None
        pitches = []
        for spectrum, peak in spectra:
            hz = self.reader.push(spectrum, peak)
            pitches.append(hz)
            pattern = self.note(hz) or pattern
        self.pitches = tuple(pitches)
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
        if self.reader.masked_ms > 64:
            self.melody.block("masked")
        return self.melody.observe(hz, clear=self.reader.masked_ms == 0)
