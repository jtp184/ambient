"""Replay shared RGB frames through independent CPU workers."""

import argparse
import time
from contextlib import contextmanager
from functools import partial
from pathlib import Path

import numpy as np
from PIL import Image

from bench.candidates.vision import FramePool


@contextmanager
def model(directory, kind):
    if kind == "qr":
        import zxingcpp as zx

        # Convert explicitly from RGB to luminance.
        yield lambda frame: [
            r.text
            for r in zx.read_barcodes(
                np.asarray(Image.fromarray(frame).convert("L")),
                formats=zx.BarcodeFormat.QRCode,
            )
        ]
        return
    import mediapipe as mp

    vision = mp.tasks.vision

    def image(frame):
        return mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)

    if kind == "hands":
        with vision.GestureRecognizer.create_from_model_path(
            str(directory / "gesture.task")
        ) as hands:

            def gesture(frame):
                result = hands.recognize(image(frame)).gestures
                return (
                    result[0][0].category_name
                    if len(result) == 1 and result[0]
                    else "None"
                )

            yield gesture
        return
    options = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(
            model_asset_path=str(directory / "face.task")
        ),
        output_facial_transformation_matrixes=True,
        num_faces=2,
    )
    with vision.FaceLandmarker.create_from_options(options) as face:

        def yaw(frame):
            poses = face.detect(image(frame)).facial_transformation_matrixes
            if len(poses) != 1:
                return None
            m = poses[0]
            return float(np.degrees(np.arctan2(m[0, 2], m[2, 2])))

        yield yaw


def portrait(directory):
    with Image.open(directory / "face.jpg") as im:
        return np.asarray(im.convert("RGB"))


def trial(directory):
    import zxingcpp as zx

    frame = portrait(directory).copy()
    with Image.open(directory / "thumb.jpg") as im:
        hand = np.asarray(im.convert("RGB").resize((frame.shape[1], frame.shape[0])))
    code = zx.create_barcode("ambient://context/bench", zx.BarcodeFormat.QRCode)
    patch = np.asarray(zx.write_barcode_to_image(code, scale=5))
    h, w = patch.shape
    frame[10 : 10 + h, 10 : 10 + w, :] = patch[:, :, None]
    with FramePool(frame.shape, partial(model, directory)) as pool:
        print("warmup", pool.submit(0, 3, frame))
        times = []
        for ms in range(100, 6100, 100):
            start = time.perf_counter()
            data = pool.submit(ms, 3, frame if ms <= 3000 else hand)
            times.append((time.perf_counter() - start) * 1000)
            if ms in (1000, 5000):
                print(ms, data)
        pool.submit(6200, 0)
        print(
            "p50/p95 ms", np.percentile(times, [50, 95]), "workers", len(pool.workers)
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    trial(p.parse_args().directory)
