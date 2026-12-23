"""Replay articulated whistles with varied timing, key, noise and pitch accuracy."""

import argparse
from collections import Counter
from itertools import product
from pathlib import Path

import numpy as np

from ambient.melody import SIX_NOTES, STARTERS, STEPS
from ambient.settings import Whistle
from ambient.whistle import Whistles
from bench.whistle_trials import background, detect, examples


def score(pattern, intervals=None):
    steps = pattern.split("-")
    notes = [0]
    for i, step in enumerate(steps):
        change = {"up": 1, "same": 0, "down": -1}[step]
        notes.append(
            notes[-1] + change * (intervals[i] if intervals is not None else 3)
        )
    return np.array(notes)


def phrase(
    pitches, rng, *, length=(0.18, 0.41), gap=(0.12, 0.28), noise=0.01, rate=16000
):
    """Synthesize imperfect notes with pitch drift, vibrato and random alignment."""
    parts = [np.zeros(rng.integers(round(rate * 0.1), round(rate * 0.2)))]
    for hz in pitches:
        duration = rng.uniform(*length)
        t = np.arange(round(duration * rate)) / rate
        drift = rng.uniform(-0.008, 0.008) * (t / duration - 0.5)
        vibrato = rng.uniform(0, 0.006) * np.sin(2 * np.pi * rng.uniform(4, 9) * t)
        phase = (2 * np.pi * hz / rate) * np.cumsum(1 + drift + vibrato)
        envelope = np.clip(np.minimum(t, duration - t) / 0.02, 0, 1)
        parts.append(0.1 * np.sin(phase) * envelope)
        parts.append(np.zeros(round(rate * rng.uniform(*gap))))
    parts.append(np.zeros(rate))
    samples = np.concatenate(parts)
    return samples + rng.normal(0, noise, len(samples))


def trials(count, seed, low, high, quick=False, tunes=STARTERS):
    rng = np.random.default_rng(seed)
    timing = {"length": (0.08, 0.28), "gap": (0.08, 0.25)} if quick else {}
    for _ in range(count):
        # Same notes differ by up to a quarter-semitone in either direction.
        for name, pattern in tunes.items():
            notes = score(pattern, rng.uniform(2, 5, 6)) + rng.uniform(
                -0.12, 0.12, len(pattern.split("-")) + 1
            )
            ratios = 2 ** (notes / 12)
            first = rng.uniform((low + 30) / ratios.min(), (high - 30) / ratios.max())
            yield (
                name,
                pattern,
                phrase(first * ratios, rng, noise=rng.uniform(0.005, 0.052), **timing),
            )
        key = rng.uniform(low + 100, (high - 40) / 1.5)
        for name, ratios, changes in (
            ("no movement", [1, 1, 1], {}),
            ("unclear", [1, 1.05, 1.28], {}),
            ("pair", [1.25, 1], {}),
            (
                "short",
                [1, 1.25, 1],
                {"length": (0.015, 0.035) if quick else (0.04, 0.08)},
            ),
            ("split", [1, 1.25, 1], {"gap": (0.48, 0.65)}),
            ("long", [1.25, 1, 1.25], {"length": (0.72, 0.85)}),
            ("extra", [1, 1.25] * 4, {}),
        ):
            yield (
                name,
                None,
                phrase(key * np.asarray(ratios), rng, **(timing | changes)),
            )


def every_shape():
    for length in range(2, 7):
        for steps in product(STEPS, repeat=length):
            if set(steps) == {"same"}:
                continue
            yield "-".join(steps)


def run(args):
    tunes = SIX_NOTES if args.six_notes else STARTERS
    options = Whistle(
        mode=args.mode,
        low_hz=args.low,
        high_hz=args.high,
        patterns=tunes,
        quick_notes=args.quick,
    )

    def factory():
        return Whistles(options)

    rows = {}
    for name, expected, samples in trials(
        args.count, args.seed, args.low, args.high, args.quick, tunes
    ):
        results = [event for event, _ in detect(samples, factory)]
        if results == ([expected] if expected else []):
            outcome = "hit" if expected else "quiet"
        elif not results:
            outcome = "miss"
        else:
            outcome = "unexpected"
        rows.setdefault(name, Counter())[outcome] += 1
    for name, counts in rows.items():
        print(name, dict(counts))

    if args.all_shapes:
        counts = Counter()
        for pattern in every_shape():
            pitches = score(pattern, [2] * 6)
            key = np.sqrt(args.low * args.high)
            pitches = key * 2 ** ((pitches - (pitches.min() + pitches.max()) / 2) / 12)
            samples = phrase(
                pitches,
                np.random.default_rng(args.seed),
                length=(0.1, 0.22) if args.quick else (0.18, 0.41),
            )
            events = [event for event, _ in detect(samples, factory)]
            counts[
                "hit" if events == [pattern] else "miss" if not events else "unexpected"
            ] += 1
        print("every shape", dict(counts))
    if args.clips:
        for name, samples in examples(args.clips):
            # Simulate different alignments between the note and the input block.
            shifts = Counter(
                tuple(
                    kind
                    for kind, _ in detect(np.pad(samples, (i, 0)), factory, finish=True)
                )
                for i in range(0, 512, 8)
            )
            print(name, dict(shifts))
    if args.esc50:
        categories = Counter()
        total = triggered = mapped = 0
        for name, samples in background(args.esc50, args.folds):
            events = detect(samples, factory, finish=True)
            total += 1
            if events:
                triggered += 1
                mapped += int(any(kind in tunes.values() for kind, _ in events))
                categories.update((name, kind) for kind, _ in events)
        print(
            "ESC-50",
            args.folds,
            "clips",
            total,
            "triggered",
            triggered,
            "assigned melodies",
            mapped,
            "events",
            dict(categories),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=184)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--mode", choices=["both", "melodies"], default="both")
    parser.add_argument("--low", type=int, default=1000)
    parser.add_argument("--high", type=int, default=4000)
    parser.add_argument("--all-shapes", action="store_true")
    parser.add_argument("--six-notes", action="store_true")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--clips", type=Path)
    parser.add_argument("--esc50", type=Path)
    parser.add_argument(
        "--folds", type=int, nargs="+", default=[1, 2], choices=range(1, 6)
    )
    opts = parser.parse_args()
    ratio = 2.7 if opts.six_notes else 2.1
    if not 500 <= opts.low <= opts.high / ratio <= 5000 / ratio:
        parser.error(
            f"These synthetic trials need a high/low ratio of at least {ratio} within 500–5000 Hz."
        )
    run(opts)
