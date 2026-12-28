"""Replay a moving hand fixture through the desktop tracker without a camera."""

import argparse
from collections import Counter
from math import sin
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

from ambient.desktop.workers import hand_reader, hand_sample
from ambient.gestures import smooth_rig
from bench import assets


def frames(photo):
    """Vary position, scale, spacing and image noise with a fixed seed."""
    rng = np.random.default_rng(2315)

    def place(frame, patch, x, y):
        h, w = patch.shape[:2]
        noisy = patch + rng.normal(scale=4, size=patch.shape)
        frame[y : y + h, x : x + w] = np.clip(noisy, 0, 255)

    for scale in (1, 0.75, 0.5, 0.33):
        hand = cv2.resize(photo, None, fx=scale, fy=scale)
        h, w = hand.shape[:2]
        for clip, count in (
            ("empty", 4),
            ("still", 32),
            ("sweep", 35),
            ("pair", 26),
            ("near", 20),
            ("left", 30),
            ("gap", 12),
            ("empty", 6),
        ):
            for i in range(count):
                frame = np.full((540, 960, 3), 125, np.uint8)
                expected = []
                if clip == "still" or (clip == "gap" and i % 4 == 0):
                    place(frame, hand, 232, 60)
                    expected = ["right"]
                elif clip == "sweep":
                    angle = 20 * sin(0.155 * i)
                    rotation = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
                    patch = cv2.warpAffine(
                        hand, rotation, (w, h), borderValue=(125,) * 3
                    )
                    x = 232 + round(160 * sin(0.25 * i))
                    y = 60 + round(40 * sin(0.4 * i))
                    place(frame, patch, x, y)
                    expected = ["right"]
                elif clip in ("pair", "near"):
                    x = 55 if clip == "pair" else 480 - w
                    place(frame, hand, x, 65)
                    place(frame, hand[:, ::-1], 960 - w - x, 65)
                    expected = ["left", "right"]
                elif clip == "left":
                    place(frame, hand[:, ::-1], 580 - w // 2, 65)
                    expected = ["left"]
                yield scale, clip, i, frame, expected


def trial(root, fps):
    photo = cv2.cvtColor(cv2.imread(str(root / "thumb.jpg")), cv2.COLOR_BGR2RGB)
    previous = []
    last = 0
    prior = None
    counts = Counter()
    misses = Counter()
    jitter, offset = [], []
    with hand_reader(root) as reader:
        for n, (scale, clip, i, rgb, expected) in enumerate(frames(photo)):
            ms = round(n * 1000 / fps)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = reader.recognize_for_video(image, ms)
            hands = hand_sample(result, rgb.shape[1] / rgb.shape[0])
            previous = [smooth_rig(h, previous, ms - last) for h in hands]
            last = ms
            sides = sorted(h.side for h in hands)
            if sides == expected:
                outcome = "correct"
            elif len(sides) != len(expected):
                outcome = "extra" if len(sides) > len(expected) else "missing"
            else:
                outcome = "uncertain" if "" in sides else "wrong side"
            counts[outcome] += 1
            if outcome != "correct":
                misses[scale, clip, outcome] += 1

            # Compare consecutive, matched frames only. Never bridge a loss
            # or include the transition into a stationary clip in its jitter.
            if outcome != "correct" or clip not in ("still", "sweep"):
                prior = None
                continue
            points = np.array([hands[0].wire, previous[0].wire]) * rgb.shape[0]
            if clip == "still" and i >= 8 and prior is not None:
                jitter.append(np.sum((points - prior) ** 2, axis=-1))
            if clip == "sweep":
                offset.extend(np.linalg.norm(points[0] - points[1], axis=-1))
            prior = points
    print(f"{sum(counts.values())} frames at {fps} fps", dict(counts))
    for (scale, clip, outcome), count in sorted(misses.items()):
        print(f"{scale:.0%} {clip} · {outcome} {count}")
    if jitter:
        raw, filtered = np.sqrt(np.mean(jitter, axis=(0, 2)))
        print(f"Stationary RMS step · raw {raw:.2f} px · smoothed {filtered:.2f} px")
    if offset:
        print(
            f"Sweep · 95th percentile smoothing offset {np.percentile(offset, 95):.2f} px"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--fps", type=int, default=20, choices=range(10, 31))
    args = parser.parse_args()
    if not assets.check(args.directory, {"thumb.jpg", "gesture.task"}):
        parser.error("Check the vision fixtures with python -m bench.assets vision")
    cv2.setNumThreads(1)
    trial(args.directory, args.fps)
