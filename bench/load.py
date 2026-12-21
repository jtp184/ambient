"""Paced CPU replay. Each model runs in its own process on in-memory fixtures."""

import argparse
import json
import multiprocessing as mp
import resource
import time
from pathlib import Path

import numpy as np

from bench.models import prepare
from bench.whistle import SIZE, Detector

GROUPS = (("vad", "wake", "whistle"), ("face",), ("gesture", "qr"), ("moonshine",))


def prepare_task(kind, d):
    if kind == "whistle":
        detector = Detector(0.35, True)
        audio = np.random.default_rng(184).normal(0, 0.01, SIZE)
        return lambda: detector.push(audio), 0.032
    if kind == "moonshine":
        from bench.commands import decoder
        from bench.endpoints import PiperVoice, synthesize

        audio = synthesize(PiperVoice.load(d / "piper.onnx"), "move this to the left")
        decode = decoder("base", d)
        return lambda: decode(audio), 2.0
    run, _, period = prepare(kind, d)
    return run, period


def measure(kind, d, pipe):
    run, period = prepare_task(kind, d)
    run()
    pipe.send("ready")
    start, duration = pipe.recv()
    times = []
    late = 0
    cpu = time.process_time()
    for i in range(int(duration / period)):
        due = start + i * period
        time.sleep(max(0, due - time.monotonic()))
        t = time.monotonic()
        run()
        end = time.monotonic()
        times.append(1000 * (end - t))
        late += end > due + period
    pipe.send(
        dict(
            cpu_percent=round((time.process_time() - cpu) * 100 / duration, 3),
            p95_ms=round(float(np.percentile(times, 95)), 3),
            missed=late,
            runs=len(times),
            peak_mib=round(resource.getrusage(0).ru_maxrss / 1024, 1),
        )
    )


def receive(pipe, seconds):
    if not pipe.poll(seconds):
        raise TimeoutError("Model did not respond")
    return pipe.recv()


def trial(d, level, duration):
    ctx = mp.get_context("spawn")
    workers = {}
    try:
        for group in GROUPS[:level]:
            for kind in group:
                parent, child = ctx.Pipe()
                proc = ctx.Process(target=measure, args=(kind, d, child))
                proc.start()
                child.close()
                workers[kind] = (proc, parent)
        for _, pipe in workers.values():
            receive(pipe, 60)
        start = time.monotonic() + 0.25
        for _, pipe in workers.values():
            pipe.send((start, duration))
        results = {
            kind: receive(pipe, duration + 15) for kind, (_, pipe) in workers.items()
        }
        return dict(
            level=level,
            seconds=duration,
            cpu_percent=round(sum(row["cpu_percent"] for row in results.values()), 2),
            models=results,
        )
    finally:
        for proc, pipe in workers.values():
            pipe.close()
            proc.join(1)
            if proc.is_alive():
                proc.kill()
                proc.join()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("--seconds", type=int, default=10)
    p.add_argument(
        "--levels", type=int, nargs="+", choices=range(1, 5), default=range(1, 5)
    )
    args = p.parse_args()
    if args.seconds < 2:
        p.error("Use at least two seconds")
    for level in args.levels:
        print(json.dumps(trial(args.directory, level, args.seconds)), flush=True)
