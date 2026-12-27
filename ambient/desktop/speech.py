"""Bounded, explicitly armed speech recognition for the desktop session."""

from collections import deque

import numpy as np

from ..audio import FRAME_MS, SIZE, Endpoint, Silero
from ..melody import INTERRUPTS, intervals
from ..whistle import Whistles


def recognizer(directory, kind="base"):
    import sherpa_onnx

    root = directory / f"sherpa-onnx-moonshine-{kind}-en-int8"
    model = sherpa_onnx.OfflineRecognizer.from_moonshine(
        *(
            str(root / filename)
            for filename in (
                "preprocess.onnx",
                "encode.int8.onnx",
                "uncached_decode.int8.onnx",
                "cached_decode.int8.onnx",
                "tokens.txt",
            )
        )
    )

    def decode(samples):
        stream = model.create_stream()
        stream.accept_waveform(16000, samples)
        model.decode_stream(stream)
        return stream.result.text

    return decode


def detector(directory):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    session = ort.InferenceSession(
        str(directory / "vad.onnx"), opts, providers=["CPUExecutionProvider"]
    )
    return Silero(session)


def endpoint(directory, preroll=15, *, pause_ms=320):
    return Endpoint(
        detector(directory), preroll=preroll, quiet=round(pause_ms / FRAME_MS)
    )


class AudioFrames:
    """Adapt the device clock to contiguous 32 ms, 16 kHz mono blocks."""

    def __init__(self, rate):
        self.rate = rate
        self.converter = None
        if rate != 16000:
            import soxr

            self.converter = soxr.ResampleStream(rate, 16000, 1, quality="LQ")
        self.reset()

    def reset(self):
        self.buffer = np.empty(0, dtype="f")
        if self.converter:
            self.converter.clear()

    def push(self, data):
        samples = np.asarray(data, dtype="f").reshape(-1)
        if self.converter:
            samples = self.converter.resample_chunk(samples)
        samples = np.concatenate([self.buffer, samples])
        n = len(samples) // SIZE * SIZE
        self.buffer = samples[n:].copy()
        return samples[:n].reshape(-1, SIZE)

    def timed(self, data, stamp, queued=0):
        """Estimate the end of each block, discounting unread and pending audio."""
        frames = self.push(data)
        delay = self.converter.delay() if self.converter else 0
        end = stamp - round(
            1000 * queued / self.rate + FRAME_MS * (len(self.buffer) + delay) / SIZE
        )
        for i, frame in enumerate(frames):
            yield end - (len(frames) - 1 - i) * FRAME_MS, frame


class SpeechInput:
    """No VAD history or speech decoding until the current arm request."""

    def __init__(self, detector, decode, settings=None):
        self.detector = detector
        self.decode = decode
        self.settings = settings
        self.whistles = (
            Whistles(settings.whistle)
            if settings
            and settings.desktop.whistle
            and "whistle" in settings.controls.triggers
            else None
        )
        self.cancel()

    def cancel(self, *, gap=False):
        self.serial = None
        self.onset = False
        self.trailing = False
        self.gap_floor = 0.006**2
        self.pause_peak = 0.0
        self.bend_tail = deque(maxlen=3)
        self.waiting_until = None
        if self.detector:
            self.detector.reset()
        if self.whistles:
            self.whistles.interrupt(gap=gap)

    def arm(self, serial, deadline, after_melody=False):
        interrupted = after_melody and (
            self.waiting_until is None or self.noisy_pause()
        )
        self.cancel()
        if not self.detector:
            raise ValueError("Turn on voice to speak a command.")
        if interrupted:
            return False
        self.serial = serial
        self.deadline = deadline
        if self.whistles:
            self.trailing = (
                self.whistles.glides.reason in ("rise", "fall")
                and self.whistles.glides.locked
            )
        return True

    def noisy_pause(self):
        return self.pause_peak > max(0.004**2, 9 * self.gap_floor)

    def discarded(self, frame):
        """Check energy while the GUI accepts a melody. Keep no audio."""
        if self.waiting_until is not None:
            self.pause_peak = max(self.pause_peak, float(np.mean(frame**2)))

    def check_pause(self, melody, frame):
        # An utterance begun before the final pause ends could leave just
        # its last word for the decoder. Compare block energy to the gaps
        # between notes, without retaining samples or starting speech VAD.
        if not melody.notes:
            self.gap_floor = 0.006**2
        if melody.quiet * melody.frame_ms < 64:
            self.pause_peak = 0.0
        elif melody.notes and not melody.reason:
            energy = float(np.mean(frame**2))
            if len(melody.notes) < 3:
                self.gap_floor = min(self.gap_floor, energy)
            else:
                self.pause_peak = max(self.pause_peak, energy)

    def listen_whistles(self, ms, frame):
        pattern = self.whistles.push(frame)
        if self.detector and self.whistles.bends and self.serial is None:
            # Eight quiet half-frames release a bend. Check the final three
            # full blocks for speech beginning before the ready signal.
            self.bend_tail.append(float(np.mean(frame**2)))
            if pattern in ("arch", "dip"):
                self.pause_peak = max(self.bend_tail)
                self.gap_floor = 0.006**2
        if self.waiting_until is not None and ms > self.waiting_until:
            self.waiting_until = None
        if self.waiting_until is not None:
            self.discarded(frame)
        elif (
            self.detector
            and self.serial is None
            and self.whistles.melody
            and self.settings.whistle.patterns.get("arm")
            and (pattern or not self.whistles.melody.finished)
        ):
            self.check_pause(self.whistles.melody, frame)
        if not pattern:
            return None
        meaning = self.settings.whistle.meaning(pattern, self.settings.controls)
        if meaning in INTERRUPTS:
            serial = self.serial
            self.cancel()
            return ("whistle", ms, pattern, serial)
        if self.serial is not None:
            return None
        if meaning == "ignore":
            # An unassigned tune can be shown in Commands, never dispatched.
            return ("whistle_unassigned", ms, pattern) if "-" in pattern else None
        if self.detector and meaning == "arm" and pattern not in ("rise", "fall"):
            if self.noisy_pause():
                return ("whistle_retry", ms, pattern, None)
            self.waiting_until = ms + 300
        return ("whistle", ms, pattern, None)

    def progress(self):
        """Share released relative steps and pause fraction, never audio or pitch."""
        if not self.whistles or self.serial is not None:
            return None
        melody = self.whistles.melody
        if (
            not melody
            or melody.finished
            or melody.reason
            or len(melody.notes) < 2
            or not self.settings.whistle.guidance
            or not self.settings.whistle.patterns
        ):
            return None
        return intervals(melody.notes), melody.quiet / melody.pause

    def push(self, ms, frame):
        if self.whistles and (event := self.listen_whistles(ms, frame)):
            return event
        if self.serial is None:
            return None
        serial = self.serial
        if not self.onset and ms > self.deadline:
            self.cancel()
            return ("timeout", ms, serial)
        if self.trailing:
            # Do not put the arming whistle in the speech pre-roll. The first
            # non-tonal block may already contain the beginning of a word.
            if not self.whistles.glides.gaps:
                return None
            self.trailing = False
        segment = self.detector.push(frame)
        if not segment:
            return None
        if segment.kind == "onset":
            self.onset = True
            return ("onset", ms, serial)
        self.cancel()
        if segment.kind == "final":
            return ("final", ms, serial, self.decode(segment.samples).strip())
        return ("overrun", ms, serial)
