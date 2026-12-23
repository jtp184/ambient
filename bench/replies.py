"""Time the local reader and feed synthetic English back to Moonshine, in memory."""

import argparse
import re
import time
from pathlib import Path

import numpy as np
import soxr

from ambient import models
from ambient.desktop.speech import recognizer
from ambient.desktop.synthesis import neural_voice, system_voice
from ambient.desktop.workers import require_models
from ambient.settings import Feedback

LINES = (
    "Confirm focus.",
    "Preview only.",
    "The microphone is off.",
    "Look at the window and say a command.",
    "Let's meet at the library on Tuesday afternoon.",
)


def words(text):
    return re.findall(r"[a-z]+", text.casefold().replace("’", "").replace("'", ""))


def run(args):
    require_models(args.root, "speech")
    require_models(args.voice, "voice")
    decode = recognizer(args.voice)
    start = time.perf_counter()
    neural = neural_voice(args.root)
    print(f"Model load {time.perf_counter() - start:.3f} s", flush=True)
    for speaker in [None, *args.speakers]:
        render = system_voice if speaker is None else neural
        settings = Feedback(speaker=speaker or 0)
        latencies, durations, misses = [], [], []
        for line in LINES:
            start = time.perf_counter()
            samples, rate = render(line, settings)
            latencies.append(time.perf_counter() - start)
            durations.append(len(samples) / rate)
            pcm = soxr.resample(np.asarray(samples, dtype="f"), rate, 16000)
            text = decode(np.pad(pcm, (3200, 6400)))
            if words(text) != words(line):
                misses.append((line, text))
        label = "system" if speaker is None else str(speaker)
        print(
            label,
            f"{len(LINES) - len(misses)}/{len(LINES)}",
            f"short {np.mean(latencies[:2]) * 1000:.0f} ms",
            f"render/audio {sum(latencies) / sum(durations):.2f}",
            misses,
            flush=True,
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=models.directory())
    cli.add_argument("--voice", type=Path, default=models.directory())
    cli.add_argument(
        "--speakers", type=int, nargs="+", default=[21, 77, 100, 223, 826]
    )
    run(cli.parse_args())
