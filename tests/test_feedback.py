import io
import json
import wave
from pathlib import Path

from ambient.core import Event
from ambient.feedback import NOTES, tone
from bench.offline.feedback import render
from bench.offline.replay import Session


def test_private_status():
    session = Session(Path("bench/examples/example.toml").read_text(), "linux")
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


def test_stream_notice_cleanup():
    import pytest

    from bench.offline.feedback import stream_notice

    class FakeVoice:
        def synthesize(self, text):
            yield text
            yield "second"

    r = Session(Path("bench/examples/example.toml").read_text(), "linux").router
    assert stream_notice(r, FakeVoice(), r.feed(Event(0, "notice", "hello")), None) == 0
    r.feed(Event(1, "voice", "verbal"))
    notice = r.feed(Event(2, "notice", "test"))

    def fail(chunk):
        assert r.speaking
        raise RuntimeError("sink")

    with pytest.raises(RuntimeError, match="sink"):
        stream_notice(r, FakeVoice(), notice, fail)
    assert not r.speaking
    assert (
        stream_notice(r, FakeVoice(), notice, lambda c: r.feed(Event(3, "level", "0")))
        == 1
    )
    assert not r.speaking
