"""No devices. Replay a portrait, rising whistle, and synthesized speech."""

import argparse
from functools import partial
from pathlib import Path

import numpy as np

from ambient.core import Event, Router
from ambient.whistle import Contours
from bench.commands import decoder


def poses(d):
    from bench.candidates.vision import FramePool
    from bench.vision import model, portrait

    frame = portrait(d)
    with FramePool(frame.shape, partial(model, d)) as pool:
        result = [pool.submit(ms, 2, frame)["face"] for ms in (0, 96, 192)]
    if None in result:
        raise ValueError("Expected one face")
    return result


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
