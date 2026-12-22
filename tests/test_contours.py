import numpy as np
import pytest

from ambient.core import Event, Router
from ambient.whistle import Contours


def tone(slope):
    t = np.arange(512 * 12) / 16000
    return (0.1 * np.sin(2 * np.pi * (2100 * t + slope * t**2 / 2))).reshape(-1, 512)


@pytest.mark.parametrize("slope,expected", [(500, "rise"), (-500, "fall"), (0, None)])
def test_contour(slope, expected):
    detector = Contours()
    hits = [detector.push(frame) for frame in tone(slope)]
    assert hits == [None] * 7 + [expected] + [None] * 4


def test_abrupt_jump_and_release():
    d = Contours()
    jump = tone(0)
    jump[4:] = np.sin(2 * np.pi * 2800 * np.arange(512) / 16000)
    assert all(d.push(f) is None for f in jump)
    d.push(np.zeros(512))
    assert all(d.push(f) is None for f in tone(500))
    for _ in range(2):
        d.push(np.zeros(512))
    assert any(d.push(f) == "fall" for f in tone(-500))


def test_falling_cancels():
    r = Router({"left": -20, "right": 20})
    r.feed(Event(1, "contour", "rise"))
    assert r.armed_until > 1
    r.feed(Event(2, "contour", "fall"))
    assert r.armed_until < 2
