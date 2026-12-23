"""Count accidental commands during paired performances of familiar songs."""

import argparse
import json
import wave
from collections import Counter
from pathlib import Path

import numpy as np
import soxr

from ambient import models
from ambient.melody import STARTERS
from ambient.settings import Whistle
from ambient.whistle import Whistles
from bench.whistle_trials import detect

REVISION = "96d9a5a4ea06fb722518757428e43fc7637f5f92"
ORIGIN = f"https://raw.githubusercontent.com/MLEndDatasets/HumsAndWhistles/{REVISION}/MLEndHWD_audiofiles"
PAIRS = json.loads(Path(__file__).with_name("song_pairs.json").read_text())
FILES = {
    name: {"url": f"{ORIGIN}/{name}", "size": size, "sha256": digest}
    for pair in PAIRS
    for name, size, digest in pair
}


def samples(path):
    with wave.open(str(path)) as wav:
        if wav.getsampwidth() != 2:
            raise ValueError("Expected 16-bit PCM")
        raw = wav.readframes(wav.getnframes())
        pcm = np.frombuffer(raw, "<i2").astype("f").reshape(-1, wav.getnchannels())
        return soxr.resample(pcm.mean(axis=1) / 32768, wav.getframerate(), 16000)


def summarize(clips, options):
    counts = {name: Counter() for name in options}
    total = 0
    for audio in clips:
        total += len(audio)
        for label, opts in options.items():
            row = counts[label]
            events = detect(audio, lambda opts=opts: Whistles(opts), finish=True)
            names = [key for key, _ in events]
            row["any pattern"] += bool(names)
            row["glides"] += any(key in ("rise", "fall") for key in names)
            row["starter melodies"] += any(key in STARTERS.values() for key in names)
            row.update(names)
    return total / 16000, counts


def run(directory, fetch):
    states = models.verify(directory, FILES, fetch=fetch, manifest=FILES)
    for name, state in states.items():
        if state != "ok":
            raise ValueError(f"{state} {name}. Use --fetch to download missing clips.")
    options = {
        "both": Whistle(mode="both"),
        "both quick": Whistle(mode="both", quick_notes=True),
        "melodies": Whistle(mode="melodies"),
        "quick": Whistle(mode="melodies", quick_notes=True),
        "quick wide": Whistle(
            mode="melodies", quick_notes=True, low_hz=500, high_hz=5000
        ),
    }
    for i, kind in enumerate(("humming", "whistling")):
        audio = (samples(directory / pair[i][0]) for pair in PAIRS)
        duration, counts = summarize(audio, options)
        print(kind, len(PAIRS), "clips", round(duration, 1), "seconds")
        for label, row in counts.items():
            print(label, dict(row), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, default=Path(".lab/whistles/mlend"))
    p.add_argument(
        "--fetch", action="store_true", help="Download missing WAVs from MLEnd"
    )
    args = p.parse_args()
    try:
        run(args.directory, args.fetch)
    except (ValueError, OSError) as exc:
        p.error(str(exc))
