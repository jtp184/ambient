"""Time scene reconstruction and orbiting on pinned images, without a camera."""

import argparse
import resource
from functools import partial
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from ambient.desktop.depth import DepthEstimator, tensor
from ambient.desktop.desk_scene import display_cloud
from ambient.desktop.mapping import Screen
from ambient.desktop.splats import Reconstruction, View
from ambient.desktop.workers import hand_frame
from bench import assets

# In the mirrored images, these small patches are on a face, palm and dog.
SUBJECTS = {
    "face.jpg": (0.50, 0.20),
    "thumb.jpg": (0.50, 0.57),
    "pets.jpg": (0.36, 0.52),
}


def patch(near, x, y):
    h, w = near.shape
    return np.median(
        near[
            round((y - 0.03) * h) : round((y + 0.03) * h),
            round((x - 0.03) * w) : round((x + 0.03) * w),
        ]
    )


def timings(operation, runs, *, orbit=False):
    def sample(n):
        return operation(n) if orbit else operation()

    result = sample(0)
    ms = []
    for n in range(runs):
        start = perf_counter()
        result = sample(n)
        ms.append((perf_counter() - start) * 1000)
    median, tail = np.percentile(ms, (50, 95))
    return result, f"{median:.1f}/{tail:.1f}"


def build_layers(rgb, near):
    scene = Reconstruction(rgb, near)
    _ = scene.cloud  # Include the lazy first projection data in the build time.
    return scene


def trial(directory, runs):
    start = perf_counter()
    estimate = DepthEstimator(directory)
    print(f"Verify and load {(perf_counter() - start) * 1000:.1f} ms")
    print(f"p50/p95 ms after warmup · {runs} trials · 960 × 540 renders")
    for name, location in SUBJECTS.items():
        photo = cv2.cvtColor(cv2.imread(str(directory / name)), cv2.COLOR_BGR2RGB)
        w, h, pixels = hand_frame(photo)
        rgb = np.frombuffer(pixels, np.uint8).reshape(h, w, 3)
        near, inference = timings(partial(estimate, rgb), runs)
        scene, build = timings(partial(build_layers, rgb, near), runs)
        _, orbit = timings(
            lambda i, scene=scene: scene.render(
                "splats", View(960, 540, -15 + 30 * i / runs, 7, 1)
            ),
            runs,
            orbit=True,
        )
        subject, corner = patch(near, *location), patch(near, 0.10, 0.10)
        print(
            f"{name} · input {tensor(rgb).shape[2:]} · subject {subject:.2f} vs corner {corner:.2f}"
            f" · estimate {inference} · build {build} · orbit {orbit} · {len(scene.cloud.points)} splats"
        )
        if not (0 <= corner < subject <= 1):
            raise ValueError(f"Check depth ordering for {name}")
    desk = display_cloud(
        [
            Screen("left", -1080, -240, 1080, 1920),
            Screen("center", 0, 0, 3440, 1440),
            Screen("right", 3440, -240, 1080, 1920),
        ]
    )
    _, orbit = timings(
        lambda i: desk.render(View(960, 540, -30 + 60 * i / runs, 21, 1)),
        runs,
        orbit=True,
    )
    print(f"Three displays · orbit {orbit} · {len(desk.points)} splats")
    print(
        f"Peak RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.1f} MiB"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--runs", type=int, default=20)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("Use at least one trial")
    if not assets.check(args.directory, assets.GROUPS["depth"]):
        parser.error("Verify the depth fixtures with python -m bench.assets depth")
    cv2.setNumThreads(1)
    trial(args.directory, args.runs)
