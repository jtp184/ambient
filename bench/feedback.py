"""Replay sentence-level Piper output into an ASR loopback without playback."""

import argparse
import time
from pathlib import Path

from piper_tts import PiperVoice
from scipy.signal import resample_poly

from ambient.core import Event, Router
from bench.commands import decoder
from bench.offline.feedback import stream_notice


def trial(directory):
    voice = PiperVoice.load(directory / "piper.onnx")
    decode = decoder("base", directory)
    router = Router(dict(left=-25, right=25), 4)
    router.feed(Event(0, "voice", "verbal"))
    router.feed(Event(1, "target", "agent"))
    notice = router.feed(
        Event(2, "notice", "Move this to the left. Pause. Focus right.")
    )
    durations = []

    def consume(chunk):
        durations.append(len(chunk.audio_float_array) / chunk.sample_rate)
        transcript = decode(
            resample_poly(chunk.audio_float_array, 16000, chunk.sample_rate)
        )
        start = router.now
        router.feed(Event(start, "onset"))
        echo = router.feed(
            Event(start + round(1000 * durations[-1]), "final", transcript)
        )
        if not transcript.strip() or echo:
            raise RuntimeError("Empty transcription or feedback escaped playback gate")

    start = time.perf_counter()
    count = stream_notice(router, voice, notice, consume)
    if count < 2:
        raise RuntimeError("Expected multiple sentence chunks")
    wall = time.perf_counter() - start
    router.feed(Event(router.now, "onset"))
    result = router.feed(Event(router.now + 1, "final", "continue"))
    if result != {"action": "prompt", "text": "continue"}:
        raise RuntimeError("Input did not resume")
    print(
        f"sentences={count} simulated_audio={sum(durations):.2f}s synthesis_and_decode={wall:.3f}s echoes=0 resumed=yes"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    trial(p.parse_args().directory)
