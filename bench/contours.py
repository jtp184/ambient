"""Paired challenge for the original rising detector and contour classifier."""

from collections import Counter

import numpy as np

from ambient.whistle import Contours
from bench.whistle import Detector, clips


def challenges():
    yield from clips()
    rng = np.random.default_rng(184)
    t = np.arange(512 * 20) / 16000
    for _ in range(100):
        f = rng.uniform(1500, 3000)
        for label, phase in [
            ("fall", f * t - 250 * t * t),
            ("jump", f * t + 600 * np.maximum(0, t - 0.12)),
            ("fast", f * t + 500 * t * t),
        ]:
            yield (
                label,
                (0.1 * np.sin(2 * np.pi * phase) + rng.normal(0, 0.07, t.size)).reshape(
                    -1, 512
                ),
            )


if __name__ == "__main__":
    counts = Counter()
    for label, frames in challenges():
        old = Detector(0.35, True)
        new = Contours()
        counts[label, "clips"] += 1
        counts[label, "original"] += int(any(old.push(frame) for frame in frames))
        for event in {new.push(frame) for frame in frames} - {None}:
            counts[label, event] += 1
    for label in sorted({name for name, _ in counts}):
        print(
            label, {k: counts[label, k] for k in ("clips", "original", "rise", "fall")}
        )
