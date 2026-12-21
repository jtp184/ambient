import json
import subprocess
from pathlib import Path

import pytest

from ambient.core import Event
from ambient.replay import Session, supervise

CONFIG = Path("example.toml").read_text()


def test_supervised_parity():
    local = Session(CONFIG, "linux")
    with supervise(CONFIG, "linux") as worker:
        for line in Path("example.jsonl").read_text().splitlines():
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
        ["ambient", "replay"],
        input='{"ms":10,"kind":"wake"}\n{"ms":9,"kind":"onset"}\n',
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert run.returncode == 2 and "line 2" in run.stderr
    assert json.loads(run.stdout)["status"]["armed"]


def test_calibration_roundtrip():
    from ambient.calibration import calibrate

    lines = Path("example-calibration.jsonl").read_text().splitlines()
    original = Session(CONFIG, "linux")
    calibrated = Session(calibrate(CONFIG, lines), "linux")
    assert calibrated.router.centers == original.router.centers
    assert calibrated.platform.outputs == original.platform.outputs
    with pytest.raises(ValueError, match="Missing"):
        calibrate(CONFIG, lines[:-1])
    with pytest.raises(ValueError, match="overlap"):
        calibrate(CONFIG, [lines[0], lines[1], lines[1].replace("center", "right")])
