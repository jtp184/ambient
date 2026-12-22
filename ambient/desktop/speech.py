"""Bounded, explicitly armed speech recognition for the desktop session."""

import numpy as np

from ..audio import SIZE, Endpoint, Silero
from ..whistle import Contours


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


class SpeechInput:
    """No VAD history or speech decoding until the current arm request."""

    def __init__(self, detector, decode, whistle=False, *, cancel_contours=("fall",)):
        self.detector = detector
        self.decode = decode
        self.contours = Contours() if whistle else None
        self.cancel_contours = cancel_contours
        self.cancel()

    def cancel(self):
        self.serial = None
        self.onset = False
        self.detector.reset()
        if self.contours:
            self.contours.reset()

    def arm(self, serial, deadline):
        self.cancel()
        self.serial = serial
        self.deadline = deadline

    def push(self, ms, frame):
        if self.contours and (contour := self.contours.push(frame)):
            if contour in self.cancel_contours:
                self.cancel()
                return ("contour", ms, contour)
            if self.serial is None:
                return ("contour", ms, contour)
        if self.serial is None:
            return None
        serial = self.serial
        if not self.onset and ms > self.deadline:
            self.cancel()
            return ("timeout", ms, serial)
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
