import io
import json
import wave
from pathlib import Path

from ambient.core import Event
from ambient.feedback import NOTES, render, tone
from ambient.replay import Session


def test_private_status():
    session = Session(Path("example.toml").read_text(), "linux")
    rows = [
        session.process(Event(0, "target", "agent")),
        session.process(Event(1, "approval", "PrivateReq")),
        session.process(Event(2, "notice", "PrivateText")),
    ]
    for mode in ("i3bar", "hud"):
        output = io.StringIO()
        render(rows, mode, output)
        text = output.getvalue()
        assert "Private" not in text and "approval" in text
        if mode == "i3bar":
            header, body = text.split("\n", 1)
            assert json.loads(header) == {"version": 1}
            assert len(json.loads(body)) == 3


def test_cues():
    assert len({tone(k) for k in NOTES}) == len(NOTES)
    for name in NOTES:
        with wave.open(io.BytesIO(tone(name))) as f:
            assert (f.getnchannels(), f.getsampwidth(), f.getframerate()) == (
                1,
                2,
                24000,
            )
            assert f.getnframes() == 2400 * len(NOTES[name])
