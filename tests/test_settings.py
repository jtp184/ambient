from pathlib import Path

import pytest

from ambient.calibration import calibrate
from ambient.core import Event
from ambient.replay import Session

BASE = Path("example.toml").read_text()
CUSTOM = (
    BASE
    + """
[gaze]
samples=1 # responsive
stale_ms=50
[controls]
triggers=["hotkey"]
open_listening=false
disabled_actions=["pause"]
confirm_actions=["move"]
[timing]
arm_ms=20
quiet_ms=0
[feedback]
voice="verbal"
"""
)


def run(r, *events):
    for args in events:
        result = r.feed(Event(*args))
    return result


def test_controls():
    r = Session(CUSTOM, "linux").router
    run(r, (0, "level", "4"), (1, "yaw", "0"))
    assert r.output == "center"
    assert not run(r, (2, "whistle"), (3, "onset"), (4, "final", "play"))
    assert not run(r, (5, "hotkey"), (6, "onset"), (7, "final", "pause"))
    assert (
        run(r, (8, "hotkey"), (9, "onset"), (10, "final", "move this to left"))[
            "action"
        ]
        == "confirm_required"
    )
    assert run(r, (11, "confirm"))["action"] == "move"
    assert not run(r, (12, "hotkey"), (33, "onset"), (34, "final", "play"))
    assert not run(r, (52, "focus"))
    assert run(r, (53, "input"), (53, "notice", "test"))["action"] == "speak"


def test_calibrate_preserves_comments_and_preferences():
    result = calibrate(
        CUSTOM.replace("left=-25", "left=-20"),
        Path("example-calibration.jsonl").read_text().splitlines(),
    )
    assert result == CUSTOM


@pytest.mark.parametrize(
    "setting",
    [
        "gaze.sampels=2",
        "gaze.samples=true",
        "gaze.margin_deg=nan",
        "timing.arm_ms=-1",
        'controls.codes="no"',
        'controls.triggers=["wake","wake"]',
        'feedback.target="cloud"',
    ],
)
def test_invalid_setting(setting):
    with pytest.raises(ValueError, match=setting.split("=")[0]):
        Session(setting + "\n" + BASE, "linux")
