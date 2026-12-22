import json
from pathlib import Path

import pytest

from ambient.core import Event
from bench.offline.replay import Session


def output(name, token):
    leaf = dict(type="con", id=token, window=10 + token, name="private")
    workspace = dict(
        type="workspace", id=50, nodes=[], floating_nodes=[leaf], focus=[token]
    )
    return dict(type="output", name=name, nodes=[workspace], focus=[50])


def tree(ms, *nodes):
    return Event(ms, "tree", json.dumps(dict(type="root", nodes=nodes)))


def test_swap_and_stale_selection():
    s = Session(Path("bench/examples/example.toml").read_text(), "linux")
    s.process(tree(0, output("DP-1", 1), output("DP-2", 2)))
    assert s.router.windows == dict(left=1, center=2, right=None)
    for t in (1, 81, 161):
        s.process(Event(t, "yaw", "0"))
    s.process(Event(170, "wake"))
    s.process(Event(180, "onset"))
    s.process(tree(200, output("DP-1", 2), output("DP-2", 1)))
    assert not s.process(Event(201, "final", "scroll up"))["plan"]
    s.process(Event(202, "wake"))
    s.process(Event(203, "onset"))
    s.process(tree(204, output("DP-2", 1)))
    row = s.process(Event(205, "final", "scroll up"))
    assert row["preview"]["container"] == 1 and "private" not in str(row)
    assert s.router.windows["left"] is None
    s.process(Event(206, "level", "2"))
    assert s.router.windows == dict.fromkeys(["left", "center", "right"])


def test_snapshot_validation():
    s = Session(Path("bench/examples/example.toml").read_text(), "linux")
    s.process(tree(1, output("DP-1", 1)))
    with pytest.raises(ValueError):
        s.process(tree(2, output("DP-1", 2), output("DP-2", 2)))
    assert s.router.windows["left"] == 1
    ambiguous = output("DP-1", 2)
    ambiguous["focus"] = [77]
    s.process(tree(3, ambiguous))
    assert s.router.windows["left"] is None
