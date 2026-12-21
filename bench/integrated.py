"""No devices. Replay a portrait, rising whistle, and synthesized speech."""

import argparse
import multiprocessing as mp
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path

import numpy as np

from ambient.core import Event, Router
from bench.commands import decoder
from bench.whistle import Detector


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


def speech_start(session, x):
    state = np.zeros((2, 1, 128), "f")
    padded = np.pad(x, (64, 0))
    for i in range(0, len(x) - 511, 512):
        score, state = session.run(
            None,
            dict(
                input=padded[None, i : i + 576],
                state=state,
                sr=np.array(16000, dtype="int64"),
            ),
        )
        if score.item() > 0.5:
            return i // 16


def experiment(d):
    import onnxruntime as ort
    from piper_tts import PiperVoice, SynthesisConfig
    from scipy.signal import resample_poly

    yaw = poses(d)
    print("yaw", yaw)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    session = ort.InferenceSession(
        str(d / "vad.onnx"), opts, providers=["CPUExecutionProvider"]
    )
    voice = PiperVoice.load(d / "piper.onnx")
    decode = decoder("base", d)
    t = np.arange(512 * 10) / 16000
    detector = Detector(0.35, True)
    trigger = next(
        32 * i
        for i, frame in enumerate(
            (0.1 * np.sin(2 * np.pi * (1700 * t + 250 * t * t))).reshape(-1, 512), 1
        )
        if detector.push(frame)
    )
    print("trigger", trigger)
    for phrase in [
        "move this to the left",
        "focus right",
        "scroll down",
        "workspace three",
        "pause",
        "please do not close",
        "the window is open",
        "we should move this later",
        "play it again tomorrow",
        "type of material",
        "this is a test",
        "look to the left",
        "are we close",
        "take a pause",
        "that is right",
        "where is the workspace",
    ]:
        r = Router(dict(left=-25, center=0, right=25))
        r.feed(Event(trigger, "whistle"))
        x = resample_poly(
            np.concatenate(
                [
                    c.audio_float_array
                    for c in voice.synthesize(
                        phrase, SynthesisConfig(noise_scale=0, noise_w_scale=0)
                    )
                ]
            ),
            16000,
            voice.config.sample_rate,
        )
        onset = speech_start(session, x)
        if onset is None:
            print(phrase, "no VAD")
            continue
        for ms, angle in zip((320, 400, 480), yaw):
            r.feed(Event(ms, "yaw", str(angle)))
        r.feed(Event(500 + onset, "onset"))
        text = decode(x).strip().rstrip(".!?")
        result = r.feed(Event(500 + len(x) // 16, "final", text))
        print(phrase, "=>", text, "=>", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    experiment(p.parse_args().directory)
