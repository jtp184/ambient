import pytest

from ambient.core import Event, Router


def ready():
    r = Router(dict(left=-25, center=0, right=25))
    for t in (0, 80, 160):
        r.feed(Event(t, "yaw", "0"))
    return r


def test_focus():
    r = ready()
    assert r.feed(Event(161, "focus"))["output"] == "center"
    assert not r.feed(Event(461, "focus"))
    with pytest.raises(ValueError):
        r.feed(Event(10, "focus"))


def test_uncertain():
    for kind, value in [("yaw", "12"), ("yaw", "nan"), ("level", "0"), ("yaw", "25")]:
        r = ready()
        r.feed(Event(200, kind, value))
        assert not r.feed(Event(210, "focus"))


def test_fusion():
    r = ready()
    r.feed(Event(170, "whistle"))
    r.feed(Event(180, "onset"))
    for t in (200, 280, 360):
        r.feed(Event(t, "yaw", "25"))
    assert r.feed(Event(700, "final", "move this to the left")) == dict(
        output="center", action="move", destination="left"
    )
    assert not r.feed(Event(701, "final", "close"))


@pytest.mark.parametrize(
    "events",
    [
        [(180, "onset", "")],
        [(170, "wake", ""), (180, "onset", ""), (190, "level", "0")],
        [(170, "hotkey", ""), (180, "onset", ""), (190, "final", "[unk] close")],
        [(170, "wake", ""), (180, "onset", ""), (5500, "final", "close")],
    ],
)
def test_no_action(events):
    r = ready()
    for args in events:
        assert not r.feed(Event(*args))
    assert not r.feed(Event(6000, "final", "close"))


def test_interaction():
    r = ready()
    r.feed(Event(200, "level", "3"))
    assert not r.feed(Event(201, "code", "ambient://exec/run"))
    assert r.feed(Event(210, "code", "ambient://context/bench"))["name"] == "bench"
    r.feed(Event(220, "target", "agent"))
    assert r.feed(Event(230, "approval", "a"))["action"] == "chime"
    assert r.feed(Event(240, "gesture", "Thumb_Down")) == dict(
        action="decision", request="a", allow=False
    )
    assert not r.feed(Event(250, "gesture", "Thumb_Up"))
    r.feed(Event(260, "input"))
    assert r.feed(Event(270, "notice", "hello"))["action"] == "suppress"
    r.feed(Event(280, "voice", "verbal"))
    assert r.feed(Event(2000, "notice", "hello"))["action"] == "speak"


def test_agent():
    r = ready()
    r.feed(Event(200, "target", "agent"))
    for t, playing in [(300, True), (600, False)]:
        r.feed(Event(t, "playback", "start" if playing else "stop"))
        r.feed(Event(t + 1, "hotkey"))
        r.feed(Event(t + 2, "onset"))
        assert r.feed(Event(t + 3, "final", "close")) == (
            None if playing else dict(action="prompt", text="close")
        )


def test_corpus():
    from ambient.intent import parse
    from bench.commands import cases

    assert len(list(cases())) == 50
    for phrase, expected in cases():
        assert parse(phrase) == expected


@pytest.mark.parametrize("phrase", ["type of material", "close"])
def test_confirm(phrase):
    r = ready()
    r.feed(Event(170, "hotkey"))
    r.feed(Event(180, "onset"))
    assert r.feed(Event(200, "final", phrase))["action"] == "confirm_required"
    assert r.feed(Event(210, "confirm"))["action"] == phrase.split()[0]
    assert not r.feed(Event(220, "confirm"))


def test_platforms():
    from bench.offline.platforms import LinuxPreview, MacStub

    action = dict(action="move", output="center", destination="left")
    assert LinuxPreview(dict(center="DP-1", left="DP-2")).plan(action) == [
        ["i3", "focus", "output", "DP-1"],
        ["i3", "move", "container", "to", "output", "DP-2"],
    ]
    assert MacStub().plan(action) == []
    with pytest.raises(ValueError):
        LinuxPreview(dict(center="a; kill"))


def test_asr_punctuation():
    from ambient.intent import parse

    assert parse("Pause,") == {"action": "pause"}
    assert parse("type Hello!")["text"] == "Hello!"
    assert parse("pause, close") is None


def test_cancel_aborts_utterance():
    r = ready()
    r.feed(Event(170, "wake"))
    r.feed(Event(180, "onset"))
    r.feed(Event(190, "cancel"))
    assert not r.feed(Event(200, "final", "play"))


def test_held_inputs():
    r = Router({"left": -20, "right": 20}, 3)
    code = "ambient://context/bench"
    assert r.feed(Event(0, "code", code))
    r.feed(Event(1, "target", "agent"))
    assert not r.feed(Event(2, "code", code))
    assert r.feed(Event(3, "approval", "first"))["action"] == "chime"
    assert r.feed(Event(4, "approval", "second"))["action"] == "busy"
    assert r.feed(Event(5, "gesture", "Thumb_Up"))["request"] == "first"
    r.feed(Event(6, "approval", "second"))
    assert not r.feed(Event(7, "gesture", "Thumb_Up"))
    r.feed(Event(8, "gesture", "None"))
    assert r.feed(Event(9, "gesture", "Thumb_Down"))["allow"] is False


def test_approval_needs_arming_and_expires():
    r = Router({"left": -20, "right": 20}, 4)
    r.feed(Event(0, "target", "agent"))
    r.feed(Event(1, "approval", "a"))
    r.feed(Event(2, "onset"))
    assert not r.feed(Event(3, "final", "approve"))
    r.feed(Event(10002, "onset"))
    assert r.feed(Event(10003, "final", "hello"))["action"] == "prompt"


def test_playback_survives_level_reset():
    r = ready()
    r.feed(Event(170, "playback", "start"))
    r.feed(Event(180, "level", "4"))
    r.feed(Event(190, "target", "agent"))
    r.feed(Event(200, "onset"))
    assert not r.feed(Event(210, "final", "echo"))


def test_repeated_timestamp_does_not_establish_gaze():
    r = Router({"left": -20, "right": 20})
    for _ in range(3):
        r.feed(Event(20, "yaw", "20"))
    assert not r.output


@pytest.mark.parametrize(
    "kind,value",
    [
        ("unknown", ""),
        ("target", "agnte"),
        ("playback", "oops"),
        ("level", "5"),
        ("confirm", "yes"),
        ("yaw", "invalid"),
    ],
)
def test_bad_event(kind, value):
    with pytest.raises(ValueError):
        Event(0, kind, value)


@pytest.mark.parametrize(
    "centers", [[], {"left": True, "right": 25}, {"a": 22, "b": 400}]
)
def test_invalid_calibration(centers):
    with pytest.raises(ValueError):
        Router(centers)


def test_late_transcript_cannot_consume_new_utterance():
    r = ready()
    r.feed(Event(170, "wake"))
    r.feed(Event(180, "onset", utterance=10))
    r.feed(Event(190, "hotkey"))
    r.feed(Event(200, "onset", utterance=11))
    assert not r.feed(Event(210, "final", "pause", 10))
    assert not r.feed(Event(211, "final", "pause"))
    assert r.feed(Event(212, "final", "play", 11))["action"] == "play"
    r.feed(Event(220, "hotkey"))
    r.feed(Event(221, "onset", utterance=10))
    assert not r.feed(Event(222, "final", "pause", 10))


def test_expired_approval_cannot_turn_into_prompt():
    r = ready()
    r.feed(Event(170, "target", "agent"))
    r.feed(Event(180, "approval", "test"))
    r.feed(Event(10000, "hotkey"))
    r.feed(Event(10100, "onset", utterance=1))
    assert not r.feed(Event(10200, "final", "go ahead", 1))
