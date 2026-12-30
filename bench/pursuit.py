"""Synthetic gaze calibration comparison, independent of any camera or saved map.

Run with python -m bench.pursuit --seeds 64. All methods see the same test
positions. The animated loop and continuous paths share four head turns.
The spiral and figure eight are experiments only. Compare fixed and measured
response delays, then hold the eyes still through part of the moving path.
"""

import argparse

import numpy as np

from ambient.desktop.mapping import PAIR_SPACING, Fixation, GazeMap, Screen, design
from ambient.desktop.tracking import NINE, POSES, Guide

SCREEN = Screen("desk", 0, 0, 1920, 1080)
SIGMA = (0.38, 0.38, 0.005, 0.004, 0.002, 0.002, 0.001, 0.35, *([0.003] * 5))
SIZE = (SCREEN.width, SCREEN.height)
PATH_MS = 9000


def features(xy, head):
    """A head that follows the target partway, with compensating eye rotation."""
    x, y = (xy - np.array(SIZE) / 2) / 60
    yaw, pitch, roll = -0.55 * x + head[0], 0.45 * y + head[1], head[2]
    return np.array(
        (
            yaw,
            pitch,
            (-x - yaw) * 0.009,
            (y - pitch) * 0.006,
            0.5,
            0.5,
            0.12,
            roll,
            *([0.1] * 5),
        )
    )


def spiral(t):
    angle = t * 3.5 * np.pi
    return 0.5 + np.expand_dims(0.45 * t, -1) * np.stack(
        (np.cos(angle), np.sin(angle)), axis=-1
    )


def figure_eight(t):
    angle = 2 * np.pi * t
    return 0.5 + 0.4 * np.stack((np.sin(angle), np.sin(2 * angle)), axis=-1)


def estimate_lag(path, times, data):
    """Align the two axes of head and iris motion with the displayed path.

    Use only the training stream. Neither the imposed response delay nor the
    coordinates of any independent checks are available to the estimator.
    """
    raw = data[:, :4]
    normalized = (raw - raw.mean(axis=0)) / np.maximum(raw.std(axis=0), 0.0001)
    motion = (normalized[:, :2] + normalized[:, 2:]) * (-1, 1)
    candidates = np.arange(0, 460, 10)
    positions = path(np.clip((times - candidates[:, None]) / PATH_MS, 0, 1))
    centered = positions - positions.mean(axis=1, keepdims=True)
    scores = np.mean(
        centered / positions.std(axis=1, keepdims=True) * motion, axis=(1, 2)
    )
    return candidates[scores.argmax()]


def moving_holds(path, seed, delay, correction=None, *, miss=False):
    """Sample 20 short windows of a continuous nine-second trajectory."""
    rng = np.random.default_rng(seed)
    times = np.arange(0, PATH_MS + 300, 50)
    head = np.linspace(*rng.normal(0, 0.4, (2, 3)), len(times))
    lag = times - delay + rng.normal(0, 12, len(times))
    if miss:
        # The camera still sees the eyes, but they linger at one spot.
        lag = np.where((times >= 3100) & (times < 4300), 3100, lag)
    target = path(np.clip(lag / PATH_MS, 0, 1)) * SIZE
    observed = [
        features(rng.normal(xy, 9), p) for xy, p in zip(target, head, strict=True)
    ]
    data = rng.normal(observed, SIGMA)
    if correction is None:
        correction = estimate_lag(path, times, data)
    times = (times - correction) / PATH_MS
    for start in np.linspace(0.02, 0.95, 20):
        keep = (times >= start) & (times <= start + 0.03)
        yield Fixation(
            SCREEN,
            *path(np.median(times[keep])),
            tuple(np.median(data[keep], axis=0)),
            tuple(data[keep]),
        )


def sweep(seed, delay, blink=False):
    """Replay the shipping guide at 20 Hz. Include its capture and settling times."""
    from ambient.desktop.bridge import CAPTURE_MS

    rng = np.random.default_rng(seed)
    guide = Guide([SCREEN], 0)
    clock = 0
    while not guide.result:
        if guide.samples:
            guide.reveal(clock)
        count = len(guide.samples)
        head = rng.normal(0, 0.4, 3)
        if guide.step.pose:
            _, axis, direction = POSES[guide.step.pose]
            head[axis] += 6 * direction
        offset = rng.normal(0, 8, 2)
        for frame in range(1, 161):
            ms = clock + 50 * frame
            x, y = guide.target[1:]
            if guide.flight:
                x, y = guide.flight.at(ms - delay + rng.normal(0, 12))
            sample = rng.normal(features(np.array([x, y]) * SIZE + offset, head), SIGMA)
            if blink and count % 7 == 1 and 150 <= ms - guide.ready < 300:
                sample = None
            guide.push(ms, sample)
            if len(guide.samples) > count:
                clock = ms + CAPTURE_MS
                break
        else:
            raise RuntimeError(f"Stalled at {count} with seed {seed}, {guide.hint}")
    return guide, clock


def previous_fit(seed):
    """The 33 fitting holds used by 0.4.0a2, including four training pairs."""
    rng = np.random.default_rng(seed)

    def hold(uv, turn=(0, 0, 0), pair=()):
        head = rng.normal(turn, 0.4)
        f = features(rng.normal(np.array(uv) * SIZE, 8), head)
        data = rng.normal(f, SIGMA, (19, 13))
        return Fixation(SCREEN, *uv, tuple(np.median(data, axis=0)), tuple(data), pair)

    extra = [
        (0.7, 0.5),
        (0.3, 0.5),
        (0.5, 0.3),
        (0.5, 0.7),
        (0.7, 0.3),
        (0.3, 0.7),
        (0.3, 0.3),
        (0.7, 0.7),
    ]
    rows = [hold(uv) for uv in [*NINE, *extra]]
    rows.extend(
        hold((0.5, 0.5), turn)
        for turn in [
            (0, 0, 0),
            (6, 0, 0),
            (-6, 0, 0),
            (0, -6, 0),
            (0, 6, 0),
            (0, 0, 6),
            (0, 0, -6),
            (0, 0, 0),
        ]
    )
    for u, v, dx, dy in (
        (0.36, 0.35, 1, 0),
        (0.64, 0.65, 0, -1),
        (0.64, 0.35, -1, 0),
        (0.36, 0.65, 0, 1),
    ):
        for offset in (-PAIR_SPACING / 2, PAIR_SPACING / 2):
            xy = (u + offset * dx / SCREEN.width, v + offset * dy / SCREEN.height)
            rows.append(hold(xy, pair=(u, v)))
    return GazeMap.fit(rows)


def comparison(seed, delay, blink):
    guide, clock = sweep(seed, delay, blink)
    training, _ = guide.measurements()
    poses = training[1:5]
    grid = training[:1] + training[5:]
    assert [tuple((p.u, p.v)) for p in grid] == list(NINE)
    models = {
        "alpha2": previous_fit(seed),
        "loop": guide.result,
        "nine": GazeMap.fit(grid),
    }
    for correction in (0, 160):
        samples = list(moving_holds(spiral, seed + 1000, delay, correction))
        models[f"spiral-{correction}"] = GazeMap.fit(samples + poses)

    for name, path in (("spiral", spiral), ("eight", figure_eight)):
        for miss in (False, True):
            key = f"{name}-miss" if miss else f"{name}-auto"
            samples = list(moving_holds(path, seed + 1000, delay, miss=miss))
            models[key] = GazeMap.fit(samples + poses)

    # Scores here are independent of the five single-target checks in the app.
    rng = np.random.default_rng(seed + 2000)
    xy = rng.uniform([140, 85], [1780, 995], size=(300, 2))
    metrics = {k: [] for k in models}
    for std in (0.4, 2.75):
        shifts = rng.normal(0, std, (len(xy), 3))
        truth = [features(pt, h) for pt, h in zip(xy, shifts, strict=True)]
        data = np.median(
            rng.normal(np.array(truth)[:, None, :], SIGMA, (len(xy), 6, 13)), axis=1
        )
        for name, m in models.items():
            z = (data - m.origin) / m.scale
            error = np.linalg.norm(
                design(z, m.basis) @ m.weights + m.intercept - xy, axis=1
            )
            metrics[name].extend(np.percentile(error, [50, 90]))
    return metrics, clock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=32)
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("Use at least one seed.")
    print("auto estimates delay from motion. miss also skips 1.2 s of pursuit.")
    print("Mean pixel error percentiles across runs · typical p50 p90 · turned p50 p90")
    for delay, blink in ((180, False), (310, False), (180, True)):
        rows = [comparison(seed, delay, blink) for seed in range(args.seeds)]
        duration = np.mean([clock for _, clock in rows]) / 1000
        print(
            f"lag {delay} ms · loop blinks {blink} · loop {duration:.1f} s without voice"
        )
        for key in rows[0][0]:
            scores = np.mean([metrics[key] for metrics, _ in rows], axis=0)
            print(f"  {key:12}", *(f"{s:6.1f}" for s in scores))


if __name__ == "__main__":
    main()
