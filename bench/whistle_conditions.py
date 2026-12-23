"""Challenge gestures in noise and look for triggers in unmodified read speech."""

import argparse
import hashlib
import io
import tarfile
from collections import Counter
from pathlib import Path

import numpy as np

from ambient.desktop.whistles import example
from ambient.melody import SIX_NOTES, STARTERS
from ambient.settings import Whistle
from ambient.whistle import Whistles
from bench.whistle_trials import background, detect

SPEECH_SHA256 = "39fde525e59672dc6d1551919b1478f724438a95aa55f874b576be21967e6c23"


def speech(path):
    """LibriSpeech test-clean. Read only audio members, never write files."""
    import soundfile as sf

    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SPEECH_SHA256:
            raise ValueError(
                "Expected LibriSpeech test-clean.tar.gz from bench/README.md"
            )
    with tarfile.open(path, "r|gz") as archive:
        for entry in archive:
            if entry.isfile() and entry.name.endswith(".flac"):
                samples, rate = sf.read(
                    io.BytesIO(archive.extractfile(entry).read()), dtype="float32"
                )
                if rate != 16000 or samples.ndim != 1:
                    raise ValueError("Unexpected speech clip format")
                yield samples


def negatives(path):
    settings = {
        "glides and melodies": Whistle(mode="both"),
        "quick": Whistle(mode="both", quick_notes=True),
        "quick wide": Whistle(mode="both", low_hz=500, high_hz=5000, quick_notes=True),
    }
    events = {label: Counter() for label in settings}
    triggered = Counter()
    count = total = 0
    for samples in speech(path):
        count += 1
        total += len(samples)
        for label, options in settings.items():
            result = detect(samples, lambda opts=options: Whistles(opts), finish=True)
            events[label].update(kind for kind, _ in result)
            triggered[label] += bool(result)
        if count % 500 == 0:
            print("speech clips", count, flush=True)
    print("read speech", count, "clips", round(total / 16000, 1), "seconds")
    for label, counts in events.items():
        print(label, "triggered", triggered[label], "events", dict(counts))


def mix(signal, noise, db, start):
    """Set SNR using whole-clip RMS, including natural pauses on both sides."""
    noise_rms = np.sqrt(np.mean(noise**2))
    if not noise_rms:
        raise ValueError("Empty background")
    signal_rms = np.sqrt(np.mean(signal**2))
    result = noise * (signal_rms / noise_rms) * 10 ** (-db / 20)
    result[start : start + len(signal)] += signal
    return result / max(1, abs(result).max())


def score(events, key, choices, start, end):
    """Separate unassigned patterns from a different active binding."""
    if not events:
        return "miss"
    if len(events) == 1 and events[0][0] == key and start <= events[0][1] <= end:
        return "hit"
    if any(event in choices and event != key for event, _ in events):
        return "different binding"
    if any(event == key for event, _ in events):
        return "timing or extra"
    return "unassigned"


def mixtures(path, folds, levels, quick, factory=Whistles, *, six_notes=False):
    """One cyclically assigned example per environmental clip at each level."""
    options = Whistle(mode="melodies" if six_notes else "both", quick_notes=quick)
    patterns = SIX_NOTES.values() if six_notes else ("rise", "fall", *STARTERS.values())
    phrases = {pattern: example(pattern, options) for pattern in patterns}
    choices = list(phrases)
    rng = np.random.default_rng(184)
    counts = {db: Counter() for db in levels}
    categories = Counter()
    for i, (label, noise) in enumerate(background(path, folds)):
        # Shuffle once per group of eight to balance labels without a fixed order.
        if i % len(choices) == 0:
            rng.shuffle(choices)
        key = choices[i % len(choices)]
        signal = phrases[key]
        start = rng.integers(16000, len(noise) - len(signal) - 16000)
        for db in levels:
            samples = mix(signal, noise, db, start)
            events = detect(samples, lambda: factory(options), finish=True)
            group = "glide" if key in ("rise", "fall") else "melody"
            outcome = score(
                events,
                key,
                choices,
                start / 16,
                (start + len(signal)) / 16 + options.pause_ms + 64,
            )
            if outcome == "different binding":
                categories[(db, label, key, tuple(e for e, _ in events))] += 1
            counts[db][group, outcome] += 1
    for level, row in counts.items():
        print(level, "dB", dict(row))
    print("confusions", dict(categories))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--speech", type=Path, help="LibriSpeech test-clean.tar.gz")
    parser.add_argument("--esc50", type=Path)
    parser.add_argument(
        "--folds", type=int, nargs="+", choices=range(1, 6), default=[1, 2]
    )
    parser.add_argument(
        "--levels", type=int, nargs="+", choices=range(-20, 41), default=[20, 10, 0]
    )
    parser.add_argument("--quick", action="store_true")
    parser.add_argument(
        "--six-notes",
        action="store_true",
        help="Mix eight six-note melodies with glides off",
    )
    args = parser.parse_args()
    if not (args.speech or args.esc50):
        parser.error("Choose --speech or --esc50")
    if args.speech:
        negatives(args.speech)
    if args.esc50:
        mixtures(
            args.esc50, args.folds, args.levels, args.quick, six_notes=args.six_notes
        )
