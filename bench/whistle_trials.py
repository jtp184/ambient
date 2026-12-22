"""Replay controlled glides, public whistle clips and optional ESC-50 backgrounds."""

import argparse
import csv
import hashlib
import io
import subprocess
import wave
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import soxr

from ambient.audio import FRAME_MS, SIZE
from ambient.whistle import Contours
from bench import assets

ESC_SHA256 = "661183a6f53ef04f12c9bd618fed0ddc1713280d6c94a5a5431e844ba6f6a21f"
EXAMPLES = {
    "809415": "upward glide",
    "677125": "downward glide",
    "789967": "separated notes",
    "498167": "reversal",
    "74388": "trill",
    "170817": "separated high-low-high",
    "170811": "joined low-high-low",
    "170816": "sliding call",
}


def examples(root):
    if not assets.check(root, assets.GROUPS["whistles"]):
        raise ValueError("Run python -m bench.assets whistles --fetch first.")
    for key, label in EXAMPLES.items():
        clip = root / "whistles" / f"{key}.mp3"
        raw = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(clip),
                "-f",
                "f32le",
                "-ar",
                "16000",
                "-ac",
                "1",
                "-",
            ]
        )
        yield label, np.frombuffer(raw, "<f4")


def background(path, folds):
    """Read the pinned upstream WAV files directly, without extracting the archive."""
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ESC_SHA256:
            raise ValueError("Expected the ESC-50 archive specified in bench/README.md")
    with zipfile.ZipFile(path) as archive:
        meta = next(n for n in archive.namelist() if n.endswith("/meta/esc50.csv"))
        prefix = meta.removesuffix("meta/esc50.csv")
        for row in csv.DictReader(archive.read(meta).decode().splitlines()):
            if int(row["fold"]) not in folds:
                continue
            raw = archive.read(prefix + "audio/" + row["filename"])
            with wave.open(io.BytesIO(raw)) as wav:
                pcm = np.frombuffer(wav.readframes(wav.getnframes()), "<i2")
                yield (
                    row["category"],
                    soxr.resample(pcm.astype("f") / 32768, wav.getframerate(), 16000),
                )


def glides(count, seed):
    """Vary alignment, direction, starting pitch and noise across repetitions."""
    rng = np.random.default_rng(seed)
    for _ in range(count):
        sign = rng.choice((-1, 1))
        intended = "rise" if sign > 0 else "fall"
        start = rng.uniform(1550, 2600)
        t = (np.arange(16000) - rng.integers(512, 1024)) / 16000
        e = np.clip(np.minimum(t, 0.55 - t) / 0.02, 0, 1)
        noise = rng.normal(0, rng.uniform(0.005, 0.055), len(t))
        for label, delta, expected in (
            ("smooth", 500 * t, intended),
            ("slow", 250 * t, intended),
            ("fast", 2200 * t, intended),
            ("delayed", 600 * np.maximum(t - 0.22, 0), intended),
            ("waver", 500 * t + 10 * np.sin(2 * np.pi * 8 * t), intended),
            ("steady", 0 * t, None),
            ("vibrato", 55 * np.sin(2 * np.pi * 7 * t), None),
            ("reversal", 850 * abs(t - 0.14), None),
            ("step", 130 * (t > 0.12), None),
            ("stairs", 55 * ((t > 0.08).astype(int) + (t > 0.18)), None),
            ("too short", 900 * t, None),
        ):
            envelope = e * (t <= 0.18) if label == "too short" else e
            if label == "reversal":
                envelope = e * (t <= 0.32)
            phase = (2 * np.pi / 16000) * np.cumsum(start + sign * delta)
            yield label, expected, 0.1 * envelope * np.sin(phase) + noise


def detect(samples, factory=Contours, *, finish=False):
    tracker = factory()
    padding = -len(samples) % SIZE + (32 * SIZE if finish else 0)
    frames = np.pad(samples, (0, padding)).reshape(-1, SIZE)
    return [
        (kind, i * FRAME_MS)
        for i, frame in enumerate(frames, 1)
        if (kind := tracker.push(frame))
    ]


def compare(count, seed, factory=Contours):
    rows = {}
    for label, expected, samples in glides(count, seed):
        events = detect(samples, factory)
        outcome = (
            ("hit" if expected else "quiet")
            if [e for e, _ in events] == ([expected] if expected else [])
            else "miss"
            if not events
            else "unexpected"
        )
        rows.setdefault(label, Counter())[outcome] += 1
    return rows


def run(args):
    for name, counts in compare(args.count, args.seed).items():
        print(name, dict(counts))
    if args.clips:
        for name, samples in examples(args.clips):
            print(name, detect(samples))
    if args.esc50:
        categories = Counter()
        total = triggered = 0
        for name, samples in background(args.esc50, args.folds):
            events = detect(samples)
            total += 1
            if events:
                triggered += 1
                categories.update((name, kind) for kind, _ in events)
        print(
            "ESC-50 folds",
            args.folds,
            "clips",
            total,
            "triggered",
            triggered,
            "events",
            dict(categories),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--count", type=int, default=100, help="repeats per synthetic condition"
    )
    parser.add_argument("--seed", type=int, default=184)
    parser.add_argument("--clips", type=Path, help="lab root with Freesound previews")
    parser.add_argument(
        "--esc50", type=Path, help="path to the optional ESC-50 archive"
    )
    parser.add_argument(
        "--folds", type=int, nargs="+", default=[1, 2], choices=range(1, 6)
    )
    options = parser.parse_args()
    try:
        run(options)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
