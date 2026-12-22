"""Bounded, explicitly armed speech recognition for the desktop session."""

import numpy as np

from ..audio import FRAME_MS, SIZE, Endpoint, Silero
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


def endpoint(directory, preroll=15):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    session = ort.InferenceSession(
        str(directory / "vad.onnx"), opts, providers=["CPUExecutionProvider"]
    )
    return Endpoint(Silero(session), preroll=preroll)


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
        if self.detector:
            self.detector.reset()
        if self.whistles:
            self.whistles.interrupt(gap=gap)

    def arm(self, serial, deadline):
        self.cancel()
        if not self.detector:
            raise ValueError("Turn on voice to speak a command.")
        self.serial = serial
        self.deadline = deadline
        if self.whistles:
            self.trailing = (
                self.whistles.glides.reason in ("rise", "fall")
                and self.whistles.glides.locked
            )

    def push(self, ms, frame):
        if self.whistles and (pattern := self.whistles.push(frame)):
            meaning = self.settings.whistle.meaning(pattern, self.settings.controls)
            if meaning == "cancel":
                serial = self.serial
                self.cancel()
                return ("whistle", ms, pattern, serial)
            if meaning != "ignore" and self.serial is None:
                return ("whistle", ms, pattern, None)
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
