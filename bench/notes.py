"""Compare pause lengths against unsplit Moonshine on public read speech."""

import argparse
import hashlib
import io
import re
import tarfile
import time
from collections import Counter
from pathlib import Path

import numpy as np

from ambient.audio import SIZE
from ambient.desktop.dictation import Phrases
from ambient.desktop.speech import detector, recognizer
from ambient.models import directory
from ambient.settings import Notes
from bench.whistle_conditions import SPEECH_SHA256


def distance(source, target):
    row = list(range(len(target) + 1))
    for i, word in enumerate(source, 1):
        prev = row
        row = [i]
        for j, other in enumerate(target, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j - 1] + (word != other)))
    return row[-1]


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("’", "").replace("'", ""))


def clips(path, limit):
    """Take a stable number per speaker in archive order. Verify the source first."""
    import soundfile as sf

    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SPEECH_SHA256:
            raise ValueError("Expected the test-clean archive in bench/README.md")
    labels, counts = {}, Counter()
    with tarfile.open(path, "r|gz") as archive:
        for entry in archive:
            if entry.isfile() and entry.name.endswith(".trans.txt"):
                for line in archive.extractfile(entry).read().decode().splitlines():
                    key, label = line.split(maxsplit=1)
                    labels[key] = label
    with tarfile.open(path, "r|gz") as archive:
        for entry in archive:
            if entry.isfile() and entry.name.endswith(".flac"):
                key = Path(entry.name).stem
                speaker = key.split("-")[0]
                if limit and counts[speaker] >= limit:
                    continue
                counts[speaker] += 1
                samples, rate = sf.read(
                    io.BytesIO(archive.extractfile(entry).read()), dtype="float32"
                )
                if rate != 16000 or samples.ndim != 1:
                    raise ValueError("Unexpected clip format")
                yield samples, words(labels[key])


def segments(samples, vad, pause):
    if pause == 0:
        yield samples, False
        return
    audio = np.pad(samples, (12 * SIZE, 50 * SIZE + (-len(samples)) % SIZE))
    phrases = Phrases(vad, Notes(note_pause_ms=pause))
    for frame in audio.reshape(-1, SIZE):
        if result := phrases.push(frame):
            yield result


def run(args):
    start = time.monotonic()
    vad = detector(args.root)
    decode = recognizer(args.root)
    totals = {pause: Counter() for pause in args.pause}
    times = []
    for i, (samples, reference) in enumerate(clips(args.speech, args.count), 1):
        cache = {}
        for pause, stats in totals.items():
            text = []
            parts = list(segments(samples, vad, pause))
            for part, split in parts:
                key = part.tobytes()
                if key not in cache:
                    before = time.monotonic()
                    cache[key] = words(decode(part))
                    times.append(time.monotonic() - before)
                text.extend(cache[key])
                stats["splits"] += split
            stats["errors"] += distance(reference, text)
            stats["words"] += len(reference)
            stats["parts"] += len(parts)
            stats["empty"] += not text
        if i % 100 == 0:
            print(i, round(time.monotonic() - start, 1), "s", flush=True)
    for pause, stats in totals.items():
        print(
            f"{pause or 'whole'} {i} clips, WER {100 * stats['errors'] / stats['words']:.2f}%",
            dict(stats),
        )
    print(
        "decode ms p50 / p95 / max",
        np.round(np.percentile(times, [50, 95, 100]) * 1000),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("speech", type=Path)
    cli.add_argument("--root", type=Path, default=directory())
    cli.add_argument(
        "--count", type=int, default=5, help="clips per speaker, 0 for all"
    )
    cli.add_argument("--pause", type=int, nargs="+", default=[0, 320, 576, 896])
    run(cli.parse_args())
