import json
import subprocess
import sys
from pathlib import Path

import pytest

from ambient.core import Event
from bench.offline.replay import Session, supervise

CONFIG = Path("bench/examples/example.toml").read_text()


def test_supervised_parity():
    local = Session(CONFIG, "linux")
    with supervise(CONFIG, "linux") as worker:
        for line in Path("bench/examples/example.jsonl").read_text().splitlines():
            e = Event(**json.loads(line))
            assert worker.process(e) == local.process(e)
    assert worker.proc.exitcode == 0


def test_dead_worker():
    with supervise(CONFIG, "mac") as worker:
        worker.proc.kill()
        worker.proc.join(2)
        with pytest.raises(RuntimeError, match="exited"):
            worker.process(Event(0, "wake"))


def test_config_error():
    with pytest.raises(ValueError, match="distinct output"):
        with supervise(CONFIG.replace("DP-2", "DP-1"), "linux"):
            pass


def test_cli_bad_event():
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "bench",
            "replay",
            "--config",
            "bench/examples/example.toml",
        ],
        input='{"ms":10,"kind":"wake"}\n{"ms":9,"kind":"onset"}\n',
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert run.returncode == 2 and "line 2" in run.stderr
    assert json.loads(run.stdout)["status"]["armed"]


def test_calibration_roundtrip():
    from bench.offline.calibration import calibrate

    lines = Path("bench/examples/example-calibration.jsonl").read_text().splitlines()
    original = Session(CONFIG, "linux")
    calibrated = Session(calibrate(CONFIG, lines), "linux")
    assert calibrated.router.centers == original.router.centers
    assert calibrated.platform.outputs == original.platform.outputs
    with pytest.raises(ValueError, match="Missing"):
        calibrate(CONFIG, lines[:-1])
    with pytest.raises(ValueError, match="overlap"):
        calibrate(CONFIG, [lines[0], lines[1], lines[1].replace("center", "right")])


def tracked():
    session = Session("require_window=true\n" + CONFIG, "linux")
    for t in (0, 80, 160):
        session.process(Event(t, "yaw", "0"))
    return session


@pytest.mark.parametrize(
    "initial,after,accepted",
    [
        ("123", "123", True),
        ("123", "124", False),
        ("123", "", False),
        ("", "123", False),
        ("", "", False),
    ],
)
def test_window_identity(initial, after, accepted):
    s = tracked()
    for event in (
        Event(165, "window", "center=" + initial),
        Event(170, "hotkey"),
        Event(180, "onset"),
        Event(190, "window", "center=" + after),
    ):
        s.process(event)
    result = s.process(Event(200, "final", "move this to the left"))
    assert bool(result["plan"]) == accepted
    if accepted:
        assert result["plan"][0] == ["i3", "[con_id=123]", "focus"]


def test_replaced_window_invalidates_pending_confirmation():
    s = tracked()
    for event in (
        Event(165, "window", "center=123"),
        Event(170, "hotkey"),
        Event(180, "onset"),
    ):
        s.process(event)
    assert (
        s.process(Event(200, "final", "close"))["preview"]["proposal"]["container"]
        == 123
    )
    s.process(Event(210, "window", "center=234"))
    s.process(Event(220, "window", "center=123"))
    assert not s.process(Event(230, "confirm"))["plan"]


def test_attention_expires_and_clears():
    s = Session(CONFIG, "linux")
    s.process(Event(0, "level", "3"))
    for t in range(0, 701, 100):
        s.process(Event(t, "yaw", "0"))
    for t in (710, 720, 950):
        s.process(Event(t, "blink"))
    report = s.process(Event(960, "input"))["status"]["attention"]
    assert report == dict(stable_ms=500, blinks_10s=2, inputs_10s=1, recent_input=True)
    assert s.process(Event(1000, "notice", "one"))["preview"]["action"] == "suppress"
    assert s.process(Event(2461, "notice", "two"))["preview"]["action"] == "hud"
    assert s.process(Event(10960, "notice", "three"))["status"]["attention"] == dict(
        stable_ms=0, blinks_10s=0, inputs_10s=0, recent_input=False
    )
    assert s.process(Event(11000, "level", "0"))["status"]["attention"] is None


def test_empty_window_event_blocks_monitor_fallback():
    s = Session(CONFIG, "linux")
    for t in (0, 80, 160):
        s.process(Event(t, "yaw", "0"))
    for e in (
        Event(165, "window", "center="),
        Event(170, "hotkey"),
        Event(180, "onset"),
    ):
        s.process(e)
    assert not s.process(Event(190, "final", "scroll up"))["plan"]


def test_invalid_window_id():
    with pytest.raises(ValueError):
        tracked().process(Event(170, "window", "center=123;kill"))


def test_default_palm_cancels_after_release():
    s = Session(CONFIG, "linux")
    for e in (
        Event(0, "level", "3"),
        Event(1, "target", "agent"),
        Event(2, "gesture", "Thumb_Up"),
        Event(3, "approval", "a"),
    ):
        s.process(e)
    assert s.process(Event(4, "gesture", "Open_Palm"))["status"]["approval"]
    s.process(Event(5, "gesture", "None"))
    assert not s.process(Event(6, "gesture", "Open_Palm"))["status"]["approval"]
