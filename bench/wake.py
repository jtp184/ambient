"""Paired Hey Jarvis challenge. All audio stays in memory."""

import argparse
import time
from collections import Counter
from pathlib import Path

import numpy as np
from piper_tts import PiperVoice

from bench.endpoints import espeak, synthesize

POSITIVES = (
    "hey jarvis",
    "hey jarvis pause",
    "hey jarvis move this to the left",
    "hey jarvis are you there",
)
NEGATIVES = (
    "hey",
    "jarvis",
    "hey travis",
    "hey jervis",
    "hey service",
    "hey harvest",
    "hey justice",
    "hey charles",
    "the jar is open",
    "hello computer",
    "pause",
    "move this to the left",
)


def fixtures(directory):
    rng = np.random.default_rng(184)
    voice = PiperVoice.load(directory / "piper.onnx")
    for name, say in [("piper", lambda p: synthesize(voice, p)), ("espeak", espeak)]:
        for phrase in POSITIVES + NEGATIVES:
            audio = say(phrase)
            audio = audio * (0.6 / np.max(abs(audio)))
            signal = np.pad(audio, (16000, 16000 + (-(len(audio) + 32000)) % 1280))
            for noise in (0, 0.02):
                pcm = np.clip(
                    (signal + rng.normal(0, noise, len(signal))) * 32767, -32768, 32767
                ).astype(np.int16)
                yield name, phrase, noise, pcm.reshape(-1, 1280)


def models(directory):
    import openwakeword as ow
    from livekit.wakeword import WakeWordModel

    path = next(p for p in ow.get_pretrained_model_paths() if "jarvis" in p)
    yield "openwakeword", ow.Model(wakeword_model_paths=[path])
    yield "livekit", WakeWordModel(models=[directory / "hey_jarvis.onnx"])


def run(directory):
    data = list(fixtures(directory))
    for engine, model in models(directory):
        scores = []
        elapsed = []
        model.predict(data[0][-1][0])
        for name, phrase, noise, frames in data:
            model.reset()
            peak = 0
            for frame in frames:
                t = time.perf_counter()
                values = model.predict(frame.copy())
                elapsed.append((time.perf_counter() - t) * 1000)
                peak = max(peak, max(values.values(), default=0))
            scores.append((name, phrase, noise, peak))
        print(engine, "ms p50/p95", np.percentile(elapsed, [50, 95]), flush=True)
        for threshold in (0.25, 0.5, 0.75):
            hits = Counter(
                (n, "hit" if p in POSITIVES else "false")
                for n, p, _, s in scores
                if s >= threshold
            )
            print(threshold, hits, flush=True)
        print(
            "false at .5",
            [(n, p, v) for n, p, v, s in scores if p in NEGATIVES and s >= 0.5],
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    run(p.parse_args().directory)
