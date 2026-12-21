"""Run one CPU model per process on public or synthetic fixtures."""

import argparse
import json
import resource
import time
from pathlib import Path

import numpy as np


def prepare(kind, d):
    if kind == "kokoro":
        import sherpa_onnx as so

        root = d / "kokoro-int8-multi-lang-v1_0"
        config = so.OfflineTtsKokoroModelConfig(
            model=str(root / "model.int8.onnx"),
            voices=str(root / "voices.bin"),
            tokens=str(root / "tokens.txt"),
            data_dir=str(root / "espeak-ng-data"),
            lexicon=str(root / "lexicon-us-en.txt"),
            lang="en-us",
        )
        engine = so.OfflineTts(
            so.OfflineTtsConfig(
                model=so.OfflineTtsModelConfig(kokoro=config, num_threads=2)
            )
        )
        return lambda: len(engine.generate("Move this to the left.").samples), 15, None
    if kind == "qr":
        import zxingcpp as zx

        code = zx.create_barcode("ambient://context/bench", zx.BarcodeFormat.QRCode)
        frame = np.full((1080, 1920), 255, np.uint8)
        patch = np.asarray(zx.write_barcode_to_image(code, scale=6))
        h, w = patch.shape
        frame[200 : 200 + h, 300 : 300 + w] = patch
        return (
            lambda: zx.read_barcode(frame, formats=zx.BarcodeFormat.QRCode).text,
            100,
            0.5,
        )
    if kind in ("gesture", "object"):
        import mediapipe as mp

        v = mp.tasks.vision
        if kind == "gesture":
            model = v.GestureRecognizer.create_from_model_path(str(d / "gesture.task"))
            image = mp.Image.create_from_file(str(d / "thumb.jpg"))
            return lambda: model.recognize(image).gestures[0][0].category_name, 100, 0.1
        model = v.ObjectDetector.create_from_model_path(str(d / "object.tflite"))
        image = mp.Image.create_from_file(str(d / "pets.jpg"))
        return (
            lambda: tuple(
                det.categories[0].category_name
                for det in model.detect(image).detections[:3]
            ),
            100,
            None,
        )
    if kind == "face":
        import mediapipe as mp

        v = mp.tasks.vision
        model = v.FaceLandmarker.create_from_options(
            v.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(
                    model_asset_path=str(d / "face.task")
                ),
                output_facial_transformation_matrixes=True,
            )
        )
        image = mp.Image.create_from_file(str(d / "face.jpg"))
        print(image.width, image.height)
        return (
            lambda: len(model.detect(image).facial_transformation_matrixes),
            100,
            1 / 15,
        )
    if kind == "tts":
        from piper_tts import PiperVoice

        voice = PiperVoice.load(d / "piper.onnx")
        return (
            lambda: len(
                next(voice.synthesize("Move this to the left.")).audio_int16_bytes
            ),
            15,
            None,
        )
    import subprocess

    audio = subprocess.check_output(["espeak", "--stdout", "move this to the left"])
    pcm = subprocess.check_output(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-i",
            "pipe:",
            "-ar",
            "16000",
            "-f",
            "s16le",
            "pipe:",
        ],
        input=audio,
    )
    if kind == "wake":
        import openwakeword as ow

        model = ow.Model(
            wakeword_model_paths=[
                next(
                    path for path in ow.get_pretrained_model_paths() if "jarvis" in path
                )
            ]
        )
        import itertools

        stream = itertools.cycle(
            np.pad(
                np.frombuffer(pcm, dtype="<i2"), (0, (-len(pcm) // 2) % 1280)
            ).reshape(-1, 1280)
        )
        return lambda: int(max(model.predict(next(stream)).values()) > 0.5), 500, 0.08
    if kind in ("asr", "limited"):
        import vosk

        vosk.SetLogLevel(-1)
        model = vosk.Model(str(d / "vosk-model-small-en-us-0.15"))

        def recognize():
            r = (
                vosk.KaldiRecognizer(
                    model,
                    16000,
                    json.dumps(
                        [
                            "move this to the left",
                            "move this to the right",
                            "focus center",
                            "scroll up",
                            "scroll down",
                            "[unk]",
                        ]
                    ),
                )
                if kind == "limited"
                else vosk.KaldiRecognizer(model, 16000)
            )
            r.AcceptWaveform(pcm)
            return json.loads(r.FinalResult())["text"]

        return recognize, 15, len(pcm) / 32000
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    session = ort.InferenceSession(
        str(d / "vad.onnx"), options, providers=["CPUExecutionProvider"]
    )
    samples = np.frombuffer(pcm, dtype="<i2").astype("f") / 32768
    frames = np.pad(samples, (64, (-len(samples)) % 512))
    n = (len(frames) - 64) // 512
    state = np.zeros((2, 1, 128), "f")
    i = 0

    def vad():
        nonlocal state, i
        if i == 0:
            state.fill(0)
        score, state = session.run(
            None,
            dict(
                input=frames[None, i * 512 : i * 512 + 576],
                state=state,
                sr=np.array(16000, dtype="int64"),
            ),
        )
        i = (i + 1) % n
        return int(score.item() > 0.5)

    return vad, n * 50, 0.032


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "kind",
        choices=[
            "kokoro",
            "qr",
            "gesture",
            "object",
            "limited",
            "wake",
            "face",
            "tts",
            "vad",
            "asr",
        ],
    )
    p.add_argument("directory", type=Path)
    a = p.parse_args()
    run, count, period = prepare(a.kind, a.directory)
    print(a.kind, "warmup", run())
    times = []
    results = []
    start = time.process_time()
    for _ in range(count):
        t = time.perf_counter()
        results.append(run())
        times.append(time.perf_counter() - t)
    cpu = time.process_time() - start
    from collections import Counter

    print(
        Counter(results),
        "ms",
        np.percentile(times, [50, 95]) * 1000,
        "runs/s",
        count / sum(times),
        "cpu%",
        100 * cpu / (count * period) if period else None,
        "peak MiB",
        resource.getrusage(0).ru_maxrss / 1024,
    )
