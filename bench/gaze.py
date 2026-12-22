"""Compare gaze models on identical crops, shifts and mirror images."""

import argparse
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from bench.candidates.gaze import GazeModel


def crops(d):
    import mediapipe as mp

    v = mp.tasks.vision
    image = mp.Image.create_from_file(str(d / "face.jpg"))
    opts = v.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(d / "face.task")),
        num_faces=2,
    )
    with v.FaceLandmarker.create_from_options(opts) as model:
        (face,) = model.detect(image).face_landmarks
    xy = np.array([(p.x * image.width, p.y * image.height) for p in face])
    x, y = (xy.max(0) + xy.min(0)) / 2
    side = np.ptp(xy, axis=0).max() * 1.2
    result = []
    with Image.open(d / "face.jpg") as photo:
        for dx, dy in [(0, 0), (-0.04, 0), (0.04, 0), (0, -0.04), (0, 0.04)]:
            left, top = x + side * (dx - 0.5), y + side * (dy - 0.5)
            result.append(photo.crop((left, top, left + side, top + side)))
    return result


def trial(path, images):
    model = GazeModel(path)
    base = np.array(model.estimate(images[0]))
    mirrored = model.estimate(ImageOps.mirror(images[0]))
    shifted = [model.estimate(crop) for crop in images[1:]]
    times = []
    start = time.process_time()
    for i in range(40):
        t = time.perf_counter()
        model.estimate(images[i % len(images)])
        times.append(time.perf_counter() - t)
    cpu = (time.process_time() - start) / 40
    print(
        path.name,
        "yaw/pitch",
        base,
        "mirror",
        mirrored,
        "max shift",
        abs(shifted - base).max(axis=0),
        "ms",
        np.percentile(times, [50, 95]) * 1000,
        "cpu @10Hz",
        1000 * cpu,
        flush=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    d = p.parse_args().directory
    images = crops(d)
    for name in ("mobileone_s0", "resnet50"):
        trial(d / (name + "_gaze.onnx"), images)
