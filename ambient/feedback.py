"""Short, locally synthesized audio cues."""

import io
import wave

NOTES = {
    "armed": (523, 784),
    "confirm": (659, 659),
    "cancel": (523, 392),
    "approval": (784, 988, 784),
}


def tone(name):
    import numpy as np

    rate = 24000
    t = np.arange(1920) / rate
    chunks = []
    for hz in NOTES[name]:
        signal = np.sin(2 * np.pi * hz * t) * np.hanning(len(t))
        chunks.append((signal * 5500).astype("<i2").tobytes())
        chunks.append(bytes(960))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes(b"".join(chunks))
    return buf.getvalue()
