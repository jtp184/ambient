"""Short audio cues for desktop events and the offline tone preview."""

import io
import os
import stat
import struct
import wave
from pathlib import Path

NOTES = {
    "armed": (523, 784),
    "confirm": (659, 659),
    "cancel": (523, 392),
    "approval": (784, 988, 784),
    "tap": (880,),
    "low": (330, 262, 262),
    "tick": (1320,),
    "knock": (405, 405),
    "bounce": (735, 1200, 940),
}
SOUNDS = {
    "armed": "Rise",
    "confirm": "Double tap",
    "cancel": "Fall",
    "approval": "Chime",
    "tap": "Tap",
    "low": "Low pulse",
    "tick": "High tick",
    "knock": "Double knock",
    "bounce": "Bounce",
}
STYLES = ("classic", "mellow", "wood", "glass")
# Preserve the three sounds used by older profiles. Extra events are opt-in.
EVENTS = {
    "confirm": ("Confirmation requested", "confirm", True),
    "done": ("Action completed", "armed", True),
    "cancel": ("Cancelled", "cancel", True),
    "preview": ("Action previewed", "tap", False),
    "error": ("Error", "low", False),
}


def wav(samples, rate, channels=1):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes(samples)
    return buf.getvalue()


def tone(name, volume=100, style="classic"):
    """Preserve the cadence of each event while changing its timbre."""
    import numpy as np

    rate = 24000
    t = np.arange(1920) / rate
    chunks = []
    for hz in NOTES[name]:
        phase = 2 * np.pi * hz * t
        if style == "classic":
            signal = np.sin(phase) * np.hanning(len(t))
        elif style == "mellow":
            signal = np.sin(phase * 0.65) * np.hanning(len(t)) ** 1.5
        elif style in ("wood", "glass"):
            # Fast attack, damped inharmonic partials and a short release.
            if style == "wood":
                wavelet = np.sin(phase * 0.74) + 0.38 * np.sin(phase * 1.89)
                decay = 48
            else:
                wavelet = (
                    np.sin(phase)
                    + 0.28 * np.sin(phase * 2.71)
                    + 0.13 * np.sin(phase * 4.16)
                )
                decay = 22
            envelope = (1 - np.exp(-t * 700)) * np.exp(-t * decay)
            envelope[-240:] *= np.hanning(480)[240:]
            signal = wavelet * envelope
            signal /= np.max(np.abs(signal))
        else:
            raise ValueError("Choose a built-in cue style.")
        chunks.append((signal * (55 * volume)).astype("<i2").tobytes())
        chunks.append(bytes(960))
    return wav(b"".join(chunks), rate)


def cue(sound, volume, style="classic"):
    """Render short local PCM files at a peak no louder than the built-ins."""
    if sound in SOUNDS:
        return tone(sound, volume, style)

    import numpy as np

    path = Path(sound)
    try:
        # Bound the read before parsing headers, including for files replaced
        # between selection and playback. Never pass a path to a player.
        with open(path, "rb", opener=lambda p, f: os.open(p, f | os.O_NONBLOCK)) as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise ValueError("Choose a local WAV file.")
            data = f.read(3 * 1024 * 1024)
        with wave.open(io.BytesIO(data)) as source:
            rate = source.getframerate()
            channels = source.getnchannels()
            count = source.getnframes()
            width = source.getsampwidth()
            if width not in (1, 2, 3, 4):
                raise ValueError("Choose an 8, 16, 24 or 32-bit PCM WAV file.")
            if not 1 <= count <= 3 * rate:
                raise ValueError("Choose a sound up to 3 seconds long.")
            if channels not in (1, 2) or not 8000 <= rate <= 96000:
                raise ValueError("Choose a mono or stereo WAV file at 8–96 kHz.")
            raw = source.readframes(count)
            if len(raw) != count * channels * width:
                raise EOFError
    except OSError as exc:
        raise ValueError(f"Cannot read {path.name}. Choose another sound.") from exc
    except (EOFError, wave.Error, struct.error) as exc:
        raise ValueError("Choose an uncompressed PCM WAV file.") from exc
    if width == 1:
        values = np.frombuffer(raw, "u1").astype(float) - 128
    elif width == 3:
        # Discard the least significant byte of little-endian 24-bit samples.
        values = np.frombuffer(raw, "u1").reshape(-1, 3)[:, 1:].copy().view("<i2")
    else:
        values = np.frombuffer(raw, f"<i{width}")
    values = values.astype(float)
    peak = max(1.0, np.abs(values).max())
    return wav((values * (55 * volume / peak)).astype("<i2").tobytes(), rate, channels)
