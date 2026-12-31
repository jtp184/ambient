"""Replay camera noise and small eye-only changes through the live gaze filter.

No camera, saved calibration, or user data. With --portrait, run the actual
face detector on the public test portrait with sensor noise over the eyes.
The conversion to desktop pixels is synthetic in both cases.
"""

import argparse
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from ambient.desktop.mapping import Accuracy, Screen
from ambient.desktop.reticle import Reticle
from ambient.desktop.tracking import Tracker
from ambient.settings import Gaze

SCREEN = Screen("desk", 0, 0, 1920, 1080)
CENTER = np.array(SCREEN.point(0.5, 0.5))


def tracker(noise):
    """Isolate temporal filtering. The observations are already in pixels."""
    model = SimpleNamespace(
        estimate=lambda xy: xy,
        in_range=lambda xy: True,
        checks={SCREEN.name: Accuracy(14, 25, 5, 5, 24, 18, noise)},
    )
    return Tracker([SCREEN], model, Gaze())


def noise_trace(rng, count, sigma, correlation):
    values = rng.normal(0, sigma, (count, 2))
    for i in range(1, count):
        values[i] = (
            correlation * values[i - 1] + (1 - correlation**2) ** 0.5 * values[i]
        )
    return values


def hold(noise, fps, scale):
    """Draw every 60 Hz tick, including ticks between camera measurements."""
    gaze, ring = tracker(scale), Reticle()
    samples, pixels = [], []
    ticks = 60 // fps
    for i, raw in enumerate(CENTER + noise):
        p = gaze.push(round(i * 1000 / fps), raw)
        samples.append((p.x, p.y, p.ready))
        for tick in range(i * ticks, (i + 1) * ticks):
            pixels.append(ring.position(gaze, round(tick * 1000 / 60)))
    result = np.array(samples[fps:])
    xy = result[:, :2]
    error = np.linalg.norm(xy - CENTER, axis=1)
    steps = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    drawn = np.linalg.norm(np.diff(pixels[60:], axis=0), axis=1)
    return (
        np.sqrt(np.mean(error**2)),
        np.percentile(steps, 95),
        np.percentile(drawn, 95),
        drawn.mean() * 60,
        result[:, 2].mean(),
    )


def corrections():
    """Switch between nearby locations once a second. Keep the filter running."""
    rng = np.random.default_rng(132)
    offsets = np.array([(0, 0), (24, 0), (24, 15), (0, 15)] * 25)
    targets = CENTER + np.repeat(offsets, 20, axis=0)
    raw = targets + noise_trace(rng, len(targets), 6, 0.3)
    gaze = tracker(11)
    points = [gaze.push(i * 50, v) for i, v in enumerate(raw)]
    xy = np.array([(p.x, p.y) for p in points])
    errors = np.linalg.norm(xy - targets, axis=1).reshape(-1, 20)[1:]
    return errors[:, 5].mean(), errors[:, 10].mean()


def eye_noise(directory):
    """Perturb the eye regions, leaving pose and scene fixed, in memory only."""
    import cv2

    from ambient.desktop.eyes import face_reader

    rng = np.random.default_rng(99)
    image = cv2.cvtColor(cv2.imread(str(directory / "face.jpg")), cv2.COLOR_BGR2RGB)
    observations = []
    with face_reader(directory / "face.task") as read:
        reference, reason = read(image)
        if not reference:
            raise ValueError(reason)
        height, width = image.shape[:2]
        x = round(reference[4] * width)
        y = round(reference[5] * height)
        span = round(reference[6] * width)
        for _ in range(300):
            copy = image.copy()
            eyes = copy[y - span // 4 : y + span // 4, x - span : x + span]
            noise = rng.normal(0, 8, (*eyes.shape[:2], 1))
            eyes[:] = np.clip(eyes + noise, 0, 255).round()
            values, reason = read(copy)
            if not values:
                raise ValueError(reason)
            yaw, pitch, iris_x, iris_y = values[:4]
            # Invert the head and iris relationship from bench.pursuit.
            observations.append((-yaw - iris_x / 0.009, pitch + iris_y / 0.006))
    xy = np.array(observations) * 60
    return xy - np.median(xy, axis=0)


def report(label, fps, noise, scale):
    rms, step, drawn, travel, ready = hold(noise, fps, scale)
    print(
        f"{label:10} {fps:3} {rms:9.2f} {step:13.2f} {drawn:13.2f} {travel:11.2f} {ready:9.1%}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--portrait", type=Path, help="Directory with face.jpg and face.task"
    )
    args = parser.parse_args()
    print("source     fps    rms px   gaze p95 px   ring p95 px   ring px/s     ready")
    for fps in (10, 20, 30):
        for label, correlation in (("white", 0), ("correlated", 0.45)):
            rng = np.random.default_rng(5503 - fps)
            noise = noise_trace(rng, 1500, 12, correlation)
            noise[::37] += rng.uniform(-48, 48, noise[::37].shape)
            report(label, fps, noise, 21.6)
    if args.portrait:
        noise = eye_noise(args.portrait)
        scale = np.quantile(np.linalg.norm(noise, axis=1), 0.8)
        report("portrait", 20, noise, scale)
    early, late = corrections()
    print(
        f"Mean error after 15 or 24 px shifts at 20 fps, 250 ms {early:.2f} px, 500 ms {late:.2f} px"
    )


if __name__ == "__main__":
    main()
