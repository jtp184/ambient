"""Replay a continuous synthetic wake phrase through a real command endpoint."""

import argparse
import re
from pathlib import Path

import numpy as np
from livekit.wakeword import WakeWordModel
from piper_tts import PiperVoice

from ambient.audio import FRAME_MS, SIZE, Endpoint
from ambient.config import Config
from ambient.core import Event
from bench.candidates.wake import WakeDetector
from bench.commands import decoder
from bench.endpoints import endpoint, synthesize


def run(d):
    wake = WakeDetector(WakeWordModel(models=[d / "hey_jarvis.onnx"]))
    voice = PiperVoice.load(d / "piper.onnx")
    baseline = endpoint(d)
    buffered = Endpoint(baseline.vad, quiet=25)
    decode = decoder("base", d)
    config = Config((Path(__file__).parent / "examples/profiles.toml").read_text())
    for prefix in ("hey jarvis", "hey jervis", "hey travis", "hello computer"):
        for pause in (0, 400):
            for command in ("pause", "move this to the left"):
                if pause:
                    x = np.concatenate(
                        (
                            synthesize(voice, prefix),
                            np.zeros(pause * 16),
                            synthesize(voice, command),
                        )
                    )
                else:
                    x = synthesize(voice, prefix + " " + command)
                x = x * 0.6 / np.max(abs(x))
                frames = np.pad(x, (32 * SIZE, 32 * SIZE + (-len(x)) % SIZE)).reshape(
                    -1, SIZE
                )
                for delay in (0, 64, 128, 192, "buffer"):
                    ep = buffered if delay == "buffer" else baseline
                    wake.reset()
                    ep.reset()
                    r, _ = config.select("cautious")
                    hit = transcript = preview = None
                    for i, frame in enumerate(frames, 1):
                        ms = i * FRAME_MS
                        if i % 3 == 0:
                            r.feed(Event(ms, "yaw", "0"))
                        if hit is None:
                            if wake.push(frame):
                                hit = ms
                                r.feed(Event(ms, "wake"))
                                if delay == "buffer":
                                    for previous in frames[max(0, i - 38) : i]:
                                        prior = ep.push(previous)
                                        if prior and prior.kind == "onset":
                                            r.feed(Event(ms, "onset"))
                            continue
                        if not r.speech and ms > r.armed_until:
                            break
                        if delay != "buffer" and ms - hit <= delay:
                            continue
                        event = ep.push(frame)
                        if event is None:
                            continue
                        if event.kind == "final":
                            transcript = decode(event.samples)
                            text = transcript
                            if delay == "buffer":
                                match = re.fullmatch(
                                    r"hey[, ]+jarvis[.!?, ]+(.+)", text.strip(), re.I
                                )
                                text = match[1] if match else ""
                            preview = r.feed(Event(ms, "final", text))
                            if preview and preview["action"] != "confirm_required":
                                raise RuntimeError("Unexpected direct action")
                            break
                        r.feed(Event(ms, event.kind))
                    print(
                        delay,
                        prefix,
                        pause,
                        command,
                        hit,
                        transcript,
                        preview,
                        flush=True,
                    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    run(p.parse_args().directory)
