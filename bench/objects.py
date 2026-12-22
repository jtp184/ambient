"""Time on-demand object detection and check hand-labeled points in pets.jpg."""

import argparse
import time
from pathlib import Path

import mediapipe as mp
import numpy as np

from bench.candidates.objects import Detection, identify

POINTS = (
    (0.26, 0.86, "cat"),
    (0.41, 0.57, "dog"),
    (0.65, 0.46, "dog"),
    (0.83, 0.86, "cat"),
    (0.08, 0.08, None),
)


def trial(path, image, filtered):
    v = mp.tasks.vision
    options = v.ObjectDetectorOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),
        **(dict(score_threshold=0.45, max_results=20) if filtered else {}),
    )
    with v.ObjectDetector.create_from_options(options) as model:
        model.detect(image)
        times = []
        for _ in range(20):
            start = time.perf_counter()
            rows = model.detect(image).detections
            items = [
                Detection.from_mediapipe(d, image.width, image.height) for d in rows
            ]
            labels = [
                getattr(identify(items, x, y), "label", None) for x, y, _ in POINTS
            ]
            times.append((time.perf_counter() - start) * 1000)
        print(
            path.name,
            filtered,
            len(rows),
            labels,
            "correct points",
            sum(label == expected for label, (_, _, expected) in zip(labels, POINTS)),
            "p50/p95",
            np.percentile(times, [50, 95]),
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    d = p.parse_args().directory
    image = mp.Image.create_from_file(str(d / "pets.jpg"))
    trial(d / "object.tflite", image, False)
    for name in ("object", "efficientdet_lite0", "efficientdet_lite2"):
        trial(d / (name + ".tflite"), image, True)
