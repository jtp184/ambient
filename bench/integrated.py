"""No devices. Replay a portrait, rising whistle, and synthesized speech."""

import argparse
import multiprocessing as mp
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path

import numpy as np

from ambient.core import Event, Router
from ambient.whistle import Contours
from bench.commands import decoder


def face_worker(path, name, shape, pipe):
    import mediapipe as media

    v = media.tasks.vision
    options = v.FaceLandmarkerOptions(
        base_options=media.tasks.BaseOptions(model_asset_path=str(path)),
        output_facial_transformation_matrixes=True,
    )
    shm = SharedMemory(name)
    try:
        with v.FaceLandmarker.create_from_options(options) as model:
            while pipe.recv():
                image = media.Image(
                    image_format=media.ImageFormat.SRGB,
                    data=np.ndarray(shape, np.uint8, buffer=shm.buf),
                )
                poses = model.detect(image).facial_transformation_matrixes
                if len(poses) != 1:
                    raise ValueError("expected one face")
                mat = poses[0]
                pipe.send(float(np.degrees(np.arctan2(mat[0, 2], mat[2, 2]))))
    finally:
        shm.close()


def poses(d):
    from PIL import Image

    image = np.asarray(Image.open(d / "face.jpg").convert("RGB"))
    ctx = mp.get_context("spawn")
    parent, child = ctx.Pipe()
    shm = SharedMemory(create=True, size=image.nbytes)
    proc = ctx.Process(
        target=face_worker, args=(d / "face.task", shm.name, image.shape, child)
    )
    try:
        proc.start()
        child.close()
        result = []
        for _ in range(3):
            np.ndarray(image.shape, np.uint8, buffer=shm.buf)[:] = image
            parent.send(True)
            if not parent.poll(15):
                raise TimeoutError("face worker")
            result.append(parent.recv())
        parent.send(False)
        return result
    finally:
        parent.close()
        if proc.pid:
            proc.join(3)
            if proc.is_alive():
                proc.terminate()
                proc.join()
        shm.close()
        shm.unlink()


def experiment(d):
    from piper_tts import PiperVoice

    from ambient.audio import FRAME_MS
    from bench.endpoints import NEGATIVES, endpoint, frames, synthesize

    yaw = poses(d)
    print("yaw", yaw)
    ep = endpoint(d)
    voice = PiperVoice.load(d / "piper.onnx")
    decode = decoder("base", d)
    t = np.arange(512 * 10) / 16000
    whistle = (0.1 * np.sin(2 * np.pi * (1700 * t + 250 * t * t))).reshape(-1, 512)
    for phrase in [
        "move this to the left",
        "focus right",
        "scroll down",
        "workspace three",
        "pause",
        *NEGATIVES,
    ]:
        r = Router(dict(left=-25, center=0, right=25))
        detector = Contours()
        ep.reset()
        result = text = None
        for i, frame in enumerate(
            np.vstack((whistle, frames(synthesize(voice, phrase)))), 1
        ):
            ms = i * FRAME_MS
            if i % 3 == 0:
                r.feed(Event(ms, "yaw", str(yaw[(i // 3 - 1) % len(yaw)])))
            if contour := detector.push(frame):
                ep.reset()
                r.feed(Event(ms, "contour", contour))
                continue
            if r.speech is None and ms > r.armed_until:
                continue
            event = ep.push(frame)
            if event is None:
                continue
            if event.kind == "final":
                text = decode(event.samples).strip()
                result = r.feed(Event(ms, "final", text))
                break
            r.feed(Event(ms, event.kind))
        print(phrase, "=>", text, "=>", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    experiment(p.parse_args().directory)
