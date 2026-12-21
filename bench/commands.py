"""Compare offline decoders on the same in-memory synthetic voice."""

import argparse
import time
from pathlib import Path

import numpy as np

from ambient.intent import parse


def cases():
    for name in ("left", "center", "right"):
        for verb in ("focus", "move this to"):
            for article in ("", "the "):
                yield (
                    f"{verb} {article}{name}",
                    dict(action=verb.split()[0], destination=name),
                )
    for i, word in enumerate(
        "one two three four five six seven eight nine ten".split(), 1
    ):
        for value in (str(i), word):
            yield "workspace " + value, dict(action="workspace", argument=str(i))
    for direction in ("up", "down"):
        yield "scroll " + direction, dict(action="scroll", argument=direction)
    for verb in ("pause", "play", "close"):
        yield verb, dict(action=verb)
    for phrase in (
        "hello",
        "test",
        "blue sky",
        "send it",
        "good morning",
        "new line",
        "move left",
        "pause",
        "close",
        "scroll down",
        "go home",
        "thank you",
        "all done",
    ):
        yield "type " + phrase, dict(action="type", text=phrase)


def decoder(kind, d):
    if kind in ("parakeet", "nemotron"):
        import sherpa_onnx

        root = next(d.glob("*" + kind + "*streaming*"))
        model = sherpa_onnx.OnlineRecognizer.from_transducer(
            str(root / "tokens.txt"),
            *(
                str(root / (file + ".int8.onnx"))
                for file in ["encoder", "decoder", "joiner"]
            ),
        )

        def stream_decode(x):
            stream = model.create_stream()
            for i in range(0, len(x), 1280):
                stream.accept_waveform(16000, x[i : i + 1280])
                while model.is_ready(stream):
                    model.decode_stream(stream)
            stream.accept_waveform(16000, np.zeros(8000, "f"))
            stream.input_finished()
            while model.is_ready(stream):
                model.decode_stream(stream)
            return model.get_result(stream)

        return stream_decode
    if kind == "vosk":
        import json

        import vosk

        vosk.SetLogLevel(-1)
        model = vosk.Model(str(d / "vosk-model-small-en-us-0.15"))

        def run(x):
            rec = vosk.KaldiRecognizer(model, 16000)
            rec.AcceptWaveform((x.clip(-1, 1) * 32767).astype("<i2").tobytes())
            return json.loads(rec.FinalResult())["text"]
    else:
        import sherpa_onnx

        root = d / f"sherpa-onnx-moonshine-{kind}-en-int8"
        model = sherpa_onnx.OfflineRecognizer.from_moonshine(
            *(
                str(root / file)
                for file in [
                    "preprocess.onnx",
                    "encode.int8.onnx",
                    "uncached_decode.int8.onnx",
                    "cached_decode.int8.onnx",
                    "tokens.txt",
                ]
            )
        )

        def run(x):
            stream = model.create_stream()
            stream.accept_waveform(16000, x)
            model.decode_stream(stream)
            return stream.result.text

    return run


if __name__ == "__main__":
    from piper_tts import PiperVoice, SynthesisConfig
    from scipy.signal import resample_poly

    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument(
        "models", nargs="+", choices=["parakeet", "nemotron", "tiny", "base", "vosk"]
    )
    p.add_argument("--preroll", type=int, default=0, help="leading silence in ms")
    args = p.parse_args()
    voice = PiperVoice.load(args.directory / "piper.onnx")
    fixtures = []
    for phrase, expected in cases():
        x = np.concatenate(
            [
                chunk.audio_float_array
                for chunk in voice.synthesize(
                    phrase, SynthesisConfig(noise_scale=0, noise_w_scale=0)
                )
            ]
        )
        fixtures.append(
            (
                phrase,
                expected,
                np.pad(
                    resample_poly(x, 16000, voice.config.sample_rate),
                    (16 * args.preroll, 0),
                ),
            )
        )
    for kind in args.models:
        run = decoder(kind, args.directory)
        times = []
        baseline = correct = wrong = 0
        for phrase, expected, x in fixtures:
            start = time.perf_counter()
            transcript = run(x)
            times.append(time.perf_counter() - start)
            baseline += (
                parse(transcript.lower().strip().rstrip(".!?"), words=False) == expected
            )
            got = parse(transcript.lower().strip().rstrip(".!?"))
            correct += got == expected
            wrong += got is not None and got != expected
            if got != expected:
                print(kind, phrase, "=>", transcript)
        print(
            "RESULT",
            kind,
            baseline,
            correct,
            wrong,
            len(times),
            np.percentile(times, [50, 95]) * 1000,
            flush=True,
        )
