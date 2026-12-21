"""Compare known clip boundaries against causal segmentation on paired audio."""

import argparse
import time
from collections import Counter
from pathlib import Path

import numpy as np
import onnxruntime as ort
from piper_tts import PiperVoice, SynthesisConfig
from scipy.signal import resample_poly

from ambient.audio import SIZE, Endpoint, Silero
from ambient.intent import parse
from bench.commands import cases, decoder

NEGATIVES = (
    "please do not close",
    "the window is open",
    "we should move this later",
    "play it again tomorrow",
    "type of material",
    "this is a test",
    "look to the left",
    "are we close",
    "take a pause",
    "that is right",
    "where is the workspace",
)


def synthesize(voice, phrase):
    chunks = voice.synthesize(phrase, SynthesisConfig(noise_scale=0, noise_w_scale=0))
    return resample_poly(
        np.concatenate([c.audio_float_array for c in chunks]),
        16000,
        voice.config.sample_rate,
    )


def endpoint(d, preroll=15):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    session = ort.InferenceSession(
        str(d / "vad.onnx"), opts, providers=["CPUExecutionProvider"]
    )
    return Endpoint(Silero(session), preroll=preroll)


def frames(x):
    padded = np.pad(x, (SIZE * 15, SIZE * 30 + (-len(x)) % SIZE))
    return padded.reshape(-1, SIZE)


def extract(ep, x):
    ep.reset()
    for i, frame in enumerate(frames(x), 1):
        event = ep.push(frame)
        if event and event.kind != "onset":
            return event.samples, (i - 15) * 32 - len(x) / 16
    return None, None


def score(expected, text):
    got = parse(text.strip().lower().rstrip(".!?"))
    if expected == got:
        return "ignored" if expected is None else "correct"
    if not got:
        return "miss"
    if got["action"] in ("close", "type"):
        return "wrong_confirmation"
    return "wrong_direct"


def espeak(phrase):
    import io
    import subprocess
    import wave

    wav = subprocess.check_output(["espeak", "--stdout", "-v", "en-us", phrase])
    with wave.open(io.BytesIO(wav)) as reader:
        x = (
            np.frombuffer(reader.readframes(reader.getnframes()), "<i2").astype("f")
            / 32768
        )
        return resample_poly(x, 16000, reader.getframerate())


def compare(d, alternate):
    voice = None if alternate else PiperVoice.load(d / "piper.onnx")
    decode = decoder("base", d)
    fixtures = [
        (p, e, espeak(p) if alternate else synthesize(voice, p))
        for p, e in [*cases(), *((n, None) for n in NEGATIVES)]
    ]
    for name, history in [("known", None), ("none", 0), ("short", 4), ("full", 15)]:
        if history is not None:
            ep = endpoint(d, history)
        counts = Counter()
        delay = []
        for phrase, expected, x in fixtures:
            samples, offset = (x, 0) if history is None else extract(ep, x)
            text = ""
            if samples is not None:
                start = time.perf_counter()
                text = decode(samples)
                delay.append(offset + (time.perf_counter() - start) * 1000)
            outcome = score(expected, text)
            counts[outcome] += 1
            if outcome.startswith("wrong"):
                print(name, phrase, "=>", text, outcome)
        print(
            name,
            counts,
            "clip-end + decode ms",
            np.percentile(delay, [50, 95]),
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("--espeak", action="store_true")
    args = p.parse_args()
    compare(args.directory, args.espeak)
