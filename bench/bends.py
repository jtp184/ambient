"""Test single-breath bends against varied timing, songs and speech."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np

from ambient import models
from ambient.settings import Whistle
from ambient.whistle import Whistles
from bench import song_whistles as songs
from bench.whistle_conditions import mix, speech
from bench.whistle_trials import background, detect, examples

BENDS = ("arch", "dip")


def render(rng, name, *, duration=None, amplitude=None, shape=None, noise=None):
    """Construct a frequency path in semitones, including detuning and vibrato."""
    length = duration or rng.uniform(0.30, 0.66)
    depth = amplitude or rng.uniform(4, 7)
    direction = 1 if name == "arch" else -1
    apex = rng.uniform(0.35, 0.65)
    start = rng.uniform(1600, 2500)
    offset = rng.integers(1024, 1536)
    width = round(length * 16000)
    t = np.arange(width) / width
    path = np.minimum(t / apex, (1 - t) / (1 - apex))
    if shape == "steps":
        path = ((t > 0.22) & (t < 0.67)).astype(float)
    elif shape == "trill":
        path = np.sin(t * 2 * np.pi) ** 2
    elif shape == "one-way":
        path = t
    elif shape == "abandon":
        path = np.maximum(path, t * 0.8)
    elif rng.random() < 0.5:
        path = 0.5 - 0.5 * np.cos(np.pi * path)
    drift = rng.uniform(-0.8, 0.8) * t
    vibrato = 0.08 * np.sin(t * length * 2 * np.pi * rng.uniform(5, 10))
    hz = start * 2 ** ((direction * depth * path + drift + vibrato) / 12)
    phase = np.cumsum(hz) * (2 * np.pi / 16000)
    envelope = np.clip(np.minimum(t, 1 - t) * length / 0.014, 0, 1)
    if shape == "gap":
        envelope[abs(t - apex) < 0.09] = 0
    samples = np.pad(0.1 * envelope * np.sin(phase), (offset, 8000))
    if noise is None:
        noise = rng.uniform(0.002, 0.038)
    return samples + rng.normal(0, noise, len(samples)), (width + offset) / 16


def events(data, options):
    return [
        (key, stamp)
        for key, stamp in detect(data, lambda: Whistles(options), finish=True)
        if key in BENDS
    ]


def synthetic(options, repeat, seed):
    rng = np.random.default_rng(seed)
    for case, opts in (
        ("sweep", {}),
        ("shallow", {"amplitude": 2}),
        ("fast", {"duration": 0.155}),
        ("slow", {"duration": 1.05}),
        ("steps", {"shape": "steps"}),
        ("two turns", {"shape": "trill"}),
        ("incomplete return", {"shape": "abandon"}),
        ("one way", {"shape": "one-way"}),
        ("separated", {"shape": "gap"}),
    ):
        counts = Counter()
        lag = []
        for i in range(repeat):
            direction = BENDS[i % 2]
            data, end = render(rng, direction, **opts)
            found = events(data, options)
            if [key for key, _ in found] == [direction] and case == "sweep":
                counts["hit"] += 1
                lag.append(found[0][1] - end)
            elif found:
                counts["unexpected"] += 1
            else:
                counts["miss" if case == "sweep" else "quiet"] += 1
        print(case, dict(counts), flush=True)
        if lag:
            print(
                "release to event, ms p50/95", np.round(np.percentile(lag, [50, 95]), 1)
            )


def negatives(label, data, options):
    events_found = Counter()
    clips = frames = triggered = 0
    for clip in data:
        clips += 1
        frames += len(clip)
        found = events(clip, options)
        events_found.update(key for key, _ in found)
        triggered += bool(found)
    print(
        label,
        clips,
        "clips",
        round(frames / 16000, 1),
        "s",
        triggered,
        "triggered",
        dict(events_found),
        flush=True,
    )


def environmental(path, folds, options, seed):
    rng = np.random.default_rng(seed)
    raw = Counter()
    mixed = {10: Counter(), 0: Counter()}
    for i, (category, noise) in enumerate(background(path, set(folds))):
        raw.update(category for _event in events(noise, options))
        name = BENDS[i % 2]
        signal, end = render(rng, name, noise=0)
        offset = rng.integers(16000, len(noise) - len(signal) - 16000)
        for level, counts in mixed.items():
            found = events(mix(signal, noise, level, offset), options)
            if not found:
                counts["miss"] += 1
            elif len(found) != 1 or found[0][0] != name:
                counts["other or extra"] += 1
            elif abs(found[0][1] - end - offset / 16 - 128) <= 64:
                counts["hit"] += 1
            else:
                counts["timing"] += 1
    print("ESC-50", folds, "background events", raw, "mixtures", mixed)


def run(args):
    options = Whistle(mode="bends", quick_notes=args.quick)
    if args.count:
        synthetic(options, args.count, args.seed)
    if args.examples:
        for label, data in examples(args.examples):
            shifts = [np.pad(data, (i, 0)) for i in range(0, 512, 8)]
            negatives(label, shifts, options)
    if args.songs:
        hums, whistles = zip(*songs.PAIRS, strict=True)
        for label, records in (
            ("hums", hums),
            ("songs", whistles),
            ("other", songs.HELD),
        ):
            manifest = songs.manifest(records)
            states = models.verify(args.songs, manifest, manifest=manifest)
            if any(status != "ok" for status in states.values()):
                raise ValueError("Verify the song collection with bench.song_whistles.")
            negatives(
                label, (songs.samples(args.songs / name) for name in manifest), options
            )
    if args.esc:
        environmental(args.esc, args.folds, options, args.seed)
    if args.speech:
        negatives("LibriSpeech", speech(args.speech), options)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--seed", type=int, default=18423)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--examples", type=Path)
    parser.add_argument("--songs", type=Path)
    parser.add_argument("--esc", type=Path)
    parser.add_argument("--folds", type=int, nargs="+", default=[1, 2])
    parser.add_argument("--speech", type=Path)
    run(parser.parse_args())
