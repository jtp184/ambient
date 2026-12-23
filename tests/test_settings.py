from pathlib import Path

import pytest

from ambient.core import Event
from bench.offline.calibration import calibrate
from bench.offline.replay import Session

BASE = Path("bench/examples/example.toml").read_text()
STARTER = Path("bench/examples/profiles.toml").read_text()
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
        Path("bench/examples/example-calibration.jsonl").read_text().splitlines(),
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


def test_profile_isolation_and_precedence():
    from ambient.config import Config

    cfg = Config('default_profile="quiet"\n' + STARTER)
    r, _ = cfg.select(overrides=["gaze.samples=1", 'controls.triggers=["wake"]'])
    assert r.settings.gaze.samples == 1 and r.settings.controls.triggers == ("wake",)
    assert cfg.select()[0].settings.controls.triggers == ("hotkey",)
    assert cfg.select("bench")[0].level == 3
    assert cfg.select("base")[0].settings.controls.codes
    assert Session(cfg.render(), "linux").router.settings == cfg.select()[0].settings
    with pytest.raises(ValueError, match="profiles.quiet"):
        Config(STARTER.replace("gestures", "gesture"))
    with pytest.raises(ValueError, match="Unknown profile"):
        cfg.select("typo")


def test_personal_config(tmp_path, monkeypatch):
    import subprocess
    import sys

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("AMBIENT_CONFIG", raising=False)

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "ambient", "config", *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )

    path = tmp_path / "ambient" / "config.toml"
    assert cli("init").returncode == 0
    original = path.read_bytes()
    assert cli("init").returncode == 2
    assert cli("path").stdout.strip() == str(path)
    assert cli("check").returncode == 0
    assert "quiet" in cli("list").stdout
    assert (
        "samples = 4"
        in cli("show", "--profile", "quiet", "--set", "gaze.samples=4").stdout
    )
    assert cli("show", "--set", "gaze.samples=0").returncode == 2
    assert path.read_bytes() == original


def test_save_validates_whole_batch_and_preserves_comments(tmp_path):
    from ambient.config import Config, save

    path = tmp_path / "preferences.toml"
    initial = CUSTOM + "\n[profiles.work.gaze]\nsamples=4\n"
    path.write_text(initial)
    with pytest.raises(ValueError):
        save(path, initial, None, ["gaze.samples=2", "level=99"], [])
    assert path.read_text() == initial
    save(path, initial, None, ["gaze.samples=2", 'default_profile="work"'], [])
    changed = path.read_text()
    assert (
        "# responsive" in changed
        and Config(changed).select()[0].settings.gaze.samples == 4
    )
    save(path, changed, "work", ["timing.quiet_ms=800"], ["gaze.samples"])
    r = Config(path.read_text()).select()[0]
    assert r.settings.gaze.samples == 2 and r.settings.timing.quiet_ms == 800
    with pytest.raises(ValueError, match="changed during edit"):
        save(path, initial, None, ["level=1"], [])


NAMES = (
    CUSTOM
    + """
[vocabulary.outputs]
"big screen"="left"
[vocabulary.workspaces]
research=3
[vocabulary.phrases]
"finish up"="close"
"take five"="pause"
"""
)


def test_names_follow_controls():
    from ambient.config import Config

    r = Session(Config(NAMES).render(), "linux").router

    def say(text):
        return run(r, (0, "yaw", "0"), (1, "hotkey"), (2, "onset"), (3, "final", text))

    assert say("Focus the BIG screen.")["destination"] == "left"
    assert (
        run(r, (4, "hotkey"), (5, "onset"), (6, "final", "workspace research"))[
            "argument"
        ]
        == "3"
    )
    assert not run(r, (7, "hotkey"), (8, "onset"), (9, "final", "take five"))
    assert (
        run(r, (10, "hotkey"), (11, "onset"), (12, "final", "finish up"))["action"]
        == "confirm_required"
    )
    assert r.vocabulary.resolve("type Finish up!")["text"] == "Finish up!"


@pytest.mark.parametrize(
    "line",
    [
        'play="close"',
        'danger="run this"',
        'go="finish up"',
        'send="type text"',
        '"finish UP."="pause"',
    ],
)
def test_alias_conflicts(line):
    with pytest.raises(ValueError):
        Session(NAMES + line + "\n", "linux")


def test_quoted_edits_and_diff():
    from ambient.config import Config, change

    key = 'vocabulary.phrases."time for tea"'
    edit = key + '="pause"'
    cfg = Config(STARTER)
    assert "time for tea" in cfg.diff("quiet", [edit])
    assert not cfg.diff("base")
    updated = change(STARTER, "quiet", [edit], [])
    assert Config(updated).select("quiet")[0].vocabulary.resolve(
        "time for tea"
    ) == dict(action="pause")
    assert (
        Config(change(updated, "quiet", [], [key]))
        .select("quiet")[0]
        .vocabulary.resolve("time for tea")
        is None
    )
    with pytest.raises(ValueError):
        change(STARTER, None, ["level=3"], ["level"])


def test_switch_clears_pending_and_retains_playback():
    from bench.offline.replay import supervise

    with supervise(
        STARTER, "linux", profile="bench", overrides=["gaze.samples=1"]
    ) as worker:
        for args in [
            (0, "yaw", "0"),
            (1, "whistle"),
            (2, "onset"),
            (3, "final", "close"),
        ]:
            row = worker.process(Event(*args))
        assert row["preview"]["action"] == "confirm_required"
        row = worker.process(Event(4, "profile", "quiet"))
        assert row["status"]["profile"] == "quiet" and not row["gaze"]
        assert worker.process(Event(5, "yaw", "0"))["gaze"] == "center"
        assert not worker.process(Event(6, "confirm"))["plan"]
        assert not worker.process(Event(7, "whistle"))["status"]["armed"]
        worker.process(Event(8, "playback", "start"))
        assert worker.process(Event(9, "profile", "base"))["status"]["playback"]
        assert not worker.process(Event(10, "hotkey"))["status"]["armed"]


def test_invalid_switch_keeps_session():
    s = Session(CUSTOM, "linux")
    s.process(Event(100, "yaw", "0"))
    for event in (Event(101, "profile", "unknown"), Event(90, "profile", "base")):
        with pytest.raises(ValueError):
            s.process(event)
    assert s.router.output == "center"


def test_reference_matches_runtime_defaults():
    from ambient.settings import reference

    ref = "\n".join(reference())
    original = Session(BASE, "linux")
    resolved = Session(ref + "\n" + BASE.split("\n", 1)[1], "linux")
    assert original.router.settings == resolved.router.settings
    assert original.router.level == resolved.router.level


def test_config_precedence(tmp_path, monkeypatch):
    from ambient.config import locate

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("AMBIENT_CONFIG", raising=False)
    Path("example.toml").write_text(BASE)
    assert locate() == locate(
        creating=True
    )  # Never take preferences from the working directory.
    user = locate(creating=True)
    user.parent.mkdir()
    user.write_text(BASE)
    assert locate() == user
    monkeypatch.setenv("AMBIENT_CONFIG", "elsewhere.toml")
    assert locate() == Path("elsewhere.toml")
    assert locate("chosen.toml") == Path("chosen.toml")


@pytest.mark.parametrize(
    "source,confirm",
    [("whistle", False), ("hotkey", False), ("wake", True), ("open", True)],
)
def test_confirmation_follows_actual_source(source, confirm):
    from ambient.config import Config

    r = Config(STARTER).select("cautious", ["level=4", "gaze.samples=1"])[0]
    r.feed(Event(1, "yaw", "0"))
    if source != "open":
        r.feed(Event(2, source))
    preview = run(r, (3, "onset"), (4, "final", "pause"))
    assert preview["action"] == ("confirm_required" if confirm else "pause")
    if confirm:
        assert r.feed(Event(5, "confirm"))["action"] == "pause"


def test_restricted_agent_approval():
    from ambient.config import Config

    r = Config(STARTER).select("cautious", ["level=4"])[0]
    run(r, (0, "target", "agent"), (1, "approval", "pending"))
    assert not run(r, (2, "wake"), (3, "onset"), (4, "final", "approve"))
    assert not run(r, (5, "gesture", "Thumb_Up"))
    assert run(r, (6, "hotkey"), (7, "onset"), (8, "final", "deny")) == dict(
        action="decision", allow=False, request="pending"
    )
