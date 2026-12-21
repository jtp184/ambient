from ambient.core import Event, Router
import pytest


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
