"""Offline whistle feasibility experiment. Run once per threshold."""

import argparse
import resource
import time

import numpy as np

RATE = 16000
SIZE = 512
SECONDS = SIZE / RATE
WINDOW = np.hanning(SIZE)


class Detector:
    def __init__(self, threshold, rising=False):
        self.rising = rising
        self.threshold = threshold
        self.run = 0

    def push(self, frame):
        power = abs(np.fft.rfft(frame * WINDOW)) ** 2
        peak = int(power.argmax())
        tonal = (
            32 <= peak <= 128
            and power[peak] > 1
            and power[peak - 1 : peak + 2].sum() >= self.threshold * power.sum()
        )
        if self.run == 0:
            self.first = peak
        self.run = self.run + 1 if tonal else 0
        return self.run == 8 and (not self.rising or peak - self.first >= 3)


def clips():
    rng = np.random.default_rng(184)
    t = np.arange(RATE) / RATE
    for _ in range(100):
        f = rng.uniform(1200, 3200)
        tone = 0.1 * np.sin(2 * np.pi * f * t)
        sweep = 0.1 * np.sin(2 * np.pi * (f * t + 250 * t**2))
        noise = rng.normal(size=t.size)
        for name, signal, duration, sigma in [
            ("steady", tone, 0.4, 0.01),
            ("rising", sweep, 0.4, 0.01),
            ("noisyRise", sweep, 0.4, 0.07),
            ("noisy", tone, 0.4, 0.07),
            ("short", tone, 0.18, 0.01),
            ("noise", tone, 0, 0.07),
            ("low", 0.1 * np.sin(440 * 2 * np.pi * t), 0.4, 0.01),
            ("alarm", 0.1 * np.sin(2000 * 2 * np.pi * t), 0.6, 0.01),
        ]:
            samples = signal * ((t >= 0.2) & (t < 0.2 + duration)) + sigma * noise
            yield name, samples[: 31 * SIZE].reshape(-1, SIZE)


def benchmark(factory, data, frame_seconds):
    warm = factory()
    for frame in data[0][1]:
        warm.push(frame)
    hits = {}
    timings = []
    start = time.process_time()
    for label, frames in data:
        detector = factory()
        events = 0
        for frame in frames:
            before = time.perf_counter_ns()
            events += int(detector.push(frame))
            timings.append(time.perf_counter_ns() - before)
        hits[label] = hits.get(label, 0) + int(events > 0)
    cpu = time.process_time() - start
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(hits)
    print(
        "p50/p95 us",
        np.percentile(timings, [50, 95]) / 1000,
        "fps",
        round(len(timings) * 1e9 / sum(timings)),
        "CPU %",
        round(100 * cpu / (len(timings) * frame_seconds), 3),
        "Linux peak MiB",
        round(rss, 1),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("threshold", type=float)
    parser.add_argument("--rising", action="store_true")
    args = parser.parse_args()
    benchmark(lambda: Detector(args.threshold, args.rising), list(clips()), SECONDS)
