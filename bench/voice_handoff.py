"""Replay a whistle, a speech onset and a complete local decode without devices."""

import argparse
from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np
import soxr

from ambient.audio import FRAME_MS, SIZE
from ambient.desktop.speech import AudioFrames, SpeechInput, endpoint, recognizer
from ambient.desktop.whistles import example
from ambient.intent import parse
from ambient.settings import Settings

PHRASES = (
    "point here",
    "focus here",
    "focus right",
    "move this to the left",
    "scroll up",
    "scroll down here",
    "workspace three",
    "pause",
    "play",
    "type hello",
    "close",
)
SETTINGS = Settings.read(
    {
        "desktop": {"whistle": True},
        "whistle": {"mode": "both", "patterns": {"arm": "up-down"}},
    }
)


def energy_start(samples):
    """First 10 ms bin above 5% of the strongest speech bin, a proxy for onset."""
    padded = np.pad(samples, (0, -len(samples) % 160))
    energy = np.mean(padded.reshape(-1, 160) ** 2, axis=1)
    return int(np.argmax(energy > energy.max() * 0.05**2)) * 10


def replay(audio, whistle, speech, rate, gap_ms, lag):
    """Model arm delivery after lag complete reads and discard idle samples."""
    lead = SIZE * 5
    prefix = np.concatenate((np.zeros(lead), whistle, np.zeros(gap_ms * 16)))
    start = len(prefix) / 16 + energy_start(speech)
    recording = np.concatenate((prefix, speech, np.zeros(16000))).astype("f")
    samples = soxr.resample(recording, 16000, rate) if rate != 16000 else recording
    block = round(rate * 0.032)
    frames = AudioFrames(rate)
    armed = None
    pending = None
    onset = None
    after_melody = False
    for i, offset in enumerate(range(0, len(samples) - block + 1, block)):
        stamp = round(1000 * (offset + block) / rate)
        if pending is not None and i >= pending:
            pending = None
            frames.reset()
            if not audio.arm(1, armed + SETTINGS.timing.arm_ms, after_melody):
                return "whistle_retry", None, None
        for ms, frame in frames.timed(samples[offset : offset + block], stamp):
            event = audio.push(ms, frame)
            if not event:
                continue
            if event[0] == "whistle":
                if event[2] not in ("rise", "up-down", "arch") or armed is not None:
                    return "unexpected whistle", None, None
                pending = i + 1 + lag
                armed = stamp + FRAME_MS * lag
                after_melody = event[2] != "rise"
            elif event[0] == "onset":
                onset = ms - start
            elif event[0] == "final":
                return "final", event[3], onset
            else:
                return event[0], None, onset
    return ("no arm" if armed is None else "no final"), None, onset


def run(args):
    from bench.endpoints import NEGATIVES, espeak, synthesize

    ep = endpoint(args.directory)
    decode = recognizer(args.directory)
    if not args.espeak:
        from piper_tts import PiperVoice

        voice = PiperVoice.load(args.directory / "piper.onnx")
    fixtures = [
        (
            phrase,
            parse(phrase) if phrase in PHRASES else None,
            espeak(phrase) if args.espeak else synthesize(voice, phrase),
        )
        for phrase in (*PHRASES, *NEGATIVES)
    ]
    for gesture in args.gestures:
        opts = SETTINGS
        if gesture == "arch":
            opts = replace(SETTINGS, whistle=replace(SETTINGS.whistle, mode="bends"))
        whistle = example(gesture, opts.whistle)
        for rate in args.rates:
            for gap in args.gaps:
                counts = Counter()
                offsets = []
                for phrase, expected, speech in fixtures:
                    audio = SpeechInput(ep, decode, opts)
                    outcome, text, onset = replay(
                        audio, whistle, speech, rate, gap, args.lag
                    )
                    if onset is not None:
                        offsets.append(onset)
                    if outcome == "final":
                        intent = parse(text)
                        if intent == expected:
                            outcome = "correct" if expected else "ignored"
                        elif not intent:
                            outcome = "miss"
                        elif not expected:
                            outcome = "unexpected"
                        else:
                            outcome = "wrong"
                    if args.verbose and outcome not in ("correct", "ignored"):
                        print(phrase, "=>", text, outcome)
                    counts[outcome] += 1
                if offsets:
                    quantiles = (
                        np.round(np.percentile(offsets, [10, 50, 90]))
                        .astype(int)
                        .tolist()
                    )
                else:
                    quantiles = []
                print(
                    gesture,
                    rate,
                    "gap ms",
                    gap,
                    dict(counts),
                    "onset p10/50/90 ms",
                    quantiles,
                    flush=True,
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--rates", type=int, nargs="+", default=[16000, 44100, 48000])
    p.add_argument("--gaps", type=int, nargs="+", default=[0, 128, 512])
    p.add_argument(
        "--gestures",
        nargs="+",
        choices=("rise", "up-down", "arch"),
        default=["rise", "up-down"],
    )
    p.add_argument("--lag", type=int, default=1, choices=range(4))
    p.add_argument("--verbose", action="store_true")
    p.add_argument("--espeak", action="store_true")
    args = p.parse_args()
    if any(not 8000 <= rate <= 192000 for rate in args.rates) or any(
        not 0 <= gap <= 5000 for gap in args.gaps
    ):
        p.error("Use 8000–192000 Hz and gaps of 0–5000 ms")
    run(args)
