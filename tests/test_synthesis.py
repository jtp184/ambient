import io
import wave
from types import SimpleNamespace

import numpy as np
import pytest

from ambient import models
from ambient.config import STARTER, Config
from ambient.desktop import synthesis
from ambient.settings import Feedback, Settings


def test_reader_is_separate_and_quiet_by_default():
    assert Feedback().voice == "silent"
    config = Config('feedback.voice = "verbal"\n' + STARTER)
    assert config.select("quiet")[0].settings.feedback.voice == "silent"
    assert not models.GROUPS["voice"] & models.GROUPS["speech"]
    assert models.GROUPS["all"] == models.FILES.keys()
    for bad in [{"speaker": 904}, {"speed": 0}, {"engine": "online"}, {"volume": -1}]:
        with pytest.raises(ValueError):
            Settings.read({"feedback": bad})


def test_phrases_preserve_words_without_control_codes_or_unbounded_buffers():
    text = "Hello!\nThis is a test. " + ("a " * 80) + "b" * 200
    pieces = list(synthesis.phrases(text))
    assert pieces[:2] == ["Hello!", "This is a test."]
    assert max(map(len, pieces)) <= synthesis.CHUNK
    assert "".join(pieces).replace(" ", "") == "".join(text.split())
    assert list(synthesis.phrases("hi\x01world")) == ["hi world"]
    for text in ["!!!", " ", "a" * (synthesis.MAX_TEXT + 1)]:
        with pytest.raises(ValueError):
            list(synthesis.phrases(text))


def test_system_voice_keeps_text_off_command_line_and_scales_pcm(monkeypatch):
    commands = []

    def run(argv, **opts):
        commands.append(argv)
        assert opts["input"] == b"--secret value"
        assert opts["stderr"] == synthesis.subprocess.DEVNULL
        assert not opts.get("shell") and opts["timeout"]
        return SimpleNamespace(stdout=synthesis.wav([0, 1, -1], 22050, 100))

    monkeypatch.setattr(synthesis.subprocess, "run", run)
    audio = synthesis.wav(*synthesis.system_voice("--secret value", Feedback()), 50)
    assert "--secret" not in str(commands) and "--stdin" in commands[0]
    with wave.open(io.BytesIO(audio)) as stream:
        assert stream.getnframes() == 3 and stream.getframerate() == 22050
        assert list(np.frombuffer(stream.readframes(3), "<i2")) == [0, 16383, -16383]
    for bad in ([], [np.nan], [[1]], [np.inf]):
        with pytest.raises(ValueError):
            synthesis.wav(bad, 22050, 100)


def test_reader_never_relays_private_failure(monkeypatch):
    def fail(text, settings):
        raise ValueError(text)

    pipe = SimpleNamespace(recv=lambda: ("private", Feedback()))
    monkeypatch.setattr(synthesis, "system_voice", fail)
    with pytest.raises(ValueError, match="synthesize") as exc:
        synthesis.synthesize(pipe, None, "system")
    assert "private" not in str(exc.value)
