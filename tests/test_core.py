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
