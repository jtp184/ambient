"""Privacy-preserving status and synthetic notification tones for replay."""

import io
import json
import wave

LEVELS = ("off", "listening", "watching", "attentive", "hyper")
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


def indicator(row):
    status = row["status"]
    fields = [
        f"Ambient {row['level']} {LEVELS[row['level']]}",
        status["profile"],
        status["target"],
    ]
    if row["gaze"]:
        fields.append(row["gaze"])
    for key in ("armed", "listening", "playback", "approval", "confirm"):
        if status[key]:
            fields.append(key)
    if row["preview"]:
        fields.append(row["preview"]["action"])
    # Never interpolate transcripts, window metadata, prompt text or approval IDs.
    return " · ".join("".join(c for c in field if c.isprintable()) for field in fields)


def render(rows, mode, stream):
    if mode == "i3bar":
        print('{"version":1}\n[', file=stream, flush=True)
    last = None
    for row in rows:
        if mode == "json":
            print(json.dumps(row), file=stream, flush=True)
            continue
        line = indicator(row)
        if line == last and not row["preview"]:
            continue
        if mode == "i3bar":
            color = (
                "#f5b942"
                if row["status"]["confirm"] or row["status"]["approval"]
                else "#8bd5ca"
            )
            line_json = json.dumps([dict(full_text=line, color=color, markup="none")])
            print(
                ("," if last is not None else "") + line_json, file=stream, flush=True
            )
        else:
            print(line, file=stream, flush=True)
        last = line
    if mode == "i3bar":
        print("]", file=stream, flush=True)


def stream_notice(router, voice, preview, sink):
    """Hand each sentence to a synchronous consumer while blocking speech input."""
    from .core import Event

    if (
        not preview
        or preview.get("action") != "speak"
        or not router.ui.verbal
        or router.speaking
        or router.level < 2
    ):
        return 0
    router.feed(Event(router.now, "playback", "start"))
    count = 0
    try:
        for chunk in voice.synthesize(preview["text"]):
            if not router.speaking or not router.ui.verbal or router.level < 2:
                break
            sink(chunk)
            count += 1
            if not router.speaking or not router.ui.verbal or router.level < 2:
                break
    finally:
        if router.speaking:
            router.feed(Event(router.now, "playback", "stop"))
    return count
