"""Offline, single-utterance rendering. No playback device or file output here."""

import io
import re
import subprocess
import wave

from ..models import SPEECH_MODEL

MAX_TEXT = 4096
CHUNK = 96


def phrases(text):
    """Bound latency and memory on paragraphs and long unbroken strings alike."""
    if len(text) > MAX_TEXT:
        raise ValueError(f"Read up to {MAX_TEXT} characters at a time.")
    text = "".join(c if c.isprintable() else " " for c in text)
    text = " ".join(text.split()).replace("[[", " ").replace("]]", " ")
    if not any(c.isalnum() for c in text):
        raise ValueError("Enter some words to read.")
    while text:
        end = re.search(r"[.!?](?=\s|$)", text[: CHUNK + 1])
        n = end.end() if end and end.end() <= CHUNK else min(len(text), CHUNK)
        if n == CHUNK and len(text) > n and text[n] != " ":
            n = text.rfind(" ", 0, n)
            if n <= 0:
                n = CHUNK
        line, text = text[:n].strip(), text[n:].lstrip()
        if any(c.isalnum() for c in line):
            yield line


def espeak(text, *options):
    # Keep user text out of process listings. No SSML or option parsing.
    try:
        return subprocess.run(
            ["espeak-ng", "-v", "en-us", *options, "--stdin"],
            input=text.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=4,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Check eSpeak NG and try again.") from exc


def system_voice(text, settings):
    import numpy as np

    data = espeak(text, "--stdout", "-s", str(round(1.7 * settings.speed)))
    # eSpeak streams with an unknown length in its WAV header. Repack it
    # with the true frame count before feeding the system player.
    with wave.open(io.BytesIO(data), "rb") as src:
        if src.getnchannels() != 1 or src.getsampwidth() != 2:
            raise ValueError("Unexpected speech format.")
        samples = np.frombuffer(src.readframes(src.getnframes()), dtype="<i2")
        return samples.astype("f") / 32768, src.getframerate()


def neural_voice(directory):
    import sherpa_onnx as onnx

    root = directory / SPEECH_MODEL
    config = onnx.OfflineTtsConfig(
        model=onnx.OfflineTtsModelConfig(
            vits=onnx.OfflineTtsVitsModelConfig(
                model=str(root / "en_US-libritts_r-medium.onnx"),
                tokens=str(root / "tokens.txt"),
            ),
            num_threads=1,
        )
    )
    if not config.validate():
        raise ValueError("Check the speech model in Settings.")
    model = onnx.OfflineTts(config)

    def render(text, settings):
        ipa = espeak(text, "-q", "--ipa").decode("utf-8")
        # eSpeak puts clauses on separate lines and drops final punctuation.
        phonemes = ", ".join(line.strip() for line in ipa.splitlines() if line.strip())
        if not phonemes or len(phonemes) > 500:
            raise ValueError("Try a shorter phrase.")
        phonemes += text[-1] if text[-1] in ".?!" else "."
        params = onnx.GenerationConfig()
        params.sid = settings.speaker
        params.speed = settings.speed / 100
        params.phoneme_codepoints = [list(map(ord, phonemes))]
        audio = model.generate("", params)
        return audio.samples, audio.sample_rate

    return render


def wav(samples, rate, volume):
    import numpy as np

    data = np.asarray(samples, dtype="f")
    if (
        not rate
        or data.ndim != 1
        or not 0 < len(data) <= 60 * rate
        or not np.isfinite(data).all()
    ):
        raise ValueError("Could not render this phrase.")
    pcm = (np.clip(data, -1, 1) * (32767 * volume / 100)).astype("<i2")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes(pcm.tobytes())
    return buffer.getvalue()


def synthesize(pipe, root, engine):
    """Private worker. Only the parent supplies text, one phrase at a time."""
    from .workers import require_models

    if engine == "neural":
        require_models(root, "speech")
        render = neural_voice(root)
    else:
        render = system_voice
    while (request := pipe.recv()) != "stop":
        text, settings = request
        try:
            if not 0 < len(text) <= CHUNK:
                raise ValueError("Unexpected phrase length.")
            audio = wav(*render(text, settings), settings.volume)
        except Exception:
            # Native errors can include input text. Never relay it to Qt.
            raise ValueError(
                "Could not synthesize speech. Try a shorter phrase."
            ) from None
        pipe.send(("audio", audio))
        del audio, text, request
